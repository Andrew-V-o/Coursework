// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

interface IHalo2Verifier {
    function verifyProof(bytes calldata proof, uint256[] calldata instances) external view returns (bool);
}

/// @notice Управление доступом к кредитным условиям по ZK-подтверждённому скору.
contract CreditAccess {
    address public owner;
    IHalo2Verifier public verifier;
    bytes32 public modelCommitment;              // keccak256 от vk: привязка к версии модели
    uint256 public constant FIELD = 0x30644e72e131a029b85045b68181585d2833e84879b9709143e1f593f0000001;

    int256 public riskLow;                       // пороги в fixed-point (логит * 2^13)
    int256 public riskMid;

    mapping(bytes32 => bool)    public usedProof;
    mapping(address => uint8)   public tier;      // 0 нет, 3 лучший
    mapping(address => int256)  public score;
    mapping(address => uint256) public updatedAt;

    event ScoreAccepted(address indexed borrower, int256 score, uint8 tier, bytes32 proofHash);
    event ModelUpdated(address verifier, bytes32 commitment);

    modifier onlyOwner() { require(msg.sender == owner, "not owner"); _; }

    constructor(address v, bytes32 c, int256 low, int256 mid) {
        owner = msg.sender; verifier = IHalo2Verifier(v);
        modelCommitment = c; riskLow = low; riskMid = mid;
    }

    function submitScore(bytes calldata proof, uint256[] calldata instances) external returns (uint8) {
        require(instances.length >= 1, "no instances");
        bytes32 ph = keccak256(proof);
        require(!usedProof[ph], "proof replay");
        require(verifier.verifyProof(proof, instances), "invalid proof");
        usedProof[ph] = true;

        int256 s = decode(instances[0]);
        uint8 t = s <= riskLow ? 3 : (s <= riskMid ? 2 : 1);
        score[msg.sender] = s; tier[msg.sender] = t; updatedAt[msg.sender] = block.timestamp;
        emit ScoreAccepted(msg.sender, s, t, ph);
        return t;
    }

    /// @dev элемент поля BN254 -> знаковое fixed-point значение
    function decode(uint256 raw) public pure returns (int256) {
        require(raw < FIELD, "not a field element");
        return raw > FIELD / 2 ? -int256(FIELD - raw) : int256(raw);
    }

    /// @notice требуемое обеспечение в базисных пунктах
    function collateralBps(address who) external view returns (uint16) {
        uint8 t = tier[who];
        if (t == 3) return 12000;
        if (t == 2) return 15000;
        if (t == 1) return 20000;
        return 25000;
    }

    function setModel(address v, bytes32 c) external onlyOwner {
        verifier = IHalo2Verifier(v); modelCommitment = c; emit ModelUpdated(v, c);
    }
    function setThresholds(int256 low, int256 mid) external onlyOwner {
        require(low <= mid, "bad order"); riskLow = low; riskMid = mid;
    }
}

contract MockVerifier is IHalo2Verifier {
    bool public accept = true;
    function setAccept(bool a) external { accept = a; }
    function verifyProof(bytes calldata, uint256[] calldata) external view returns (bool) { return accept; }
}
