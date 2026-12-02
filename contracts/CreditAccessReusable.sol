// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

interface IReusableVerifier {
    function verifyProof(bytes calldata, uint256[] calldata, bytes32[] calldata)
        external view returns (bool);
}

/// @notice Слой доступа поверх ПЕРЕИСПОЛЬЗУЕМОГО верификатора.
contract CreditAccessReusable {
    uint256 constant FIELD =
        0x30644e72e131a029b85045b68181585d2833e84879b9709143e1f593f0000001;

    address public owner;
    IReusableVerifier public verifier;
    bytes32 public modelCommitment;
    int256 public riskLow;
    int256 public riskMid;

    mapping(bytes32 => bool) public usedProof;
    mapping(address => int256) public score;
    mapping(address => uint8) public tier;

    event ScoreAccepted(address indexed who, int256 s, uint8 t, bytes32 ph);
    modifier onlyOwner() { require(msg.sender == owner, "not owner"); _; }

    constructor(address v, bytes32 c, int256 lo, int256 mid) {
        owner = msg.sender; verifier = IReusableVerifier(v);
        modelCommitment = c; riskLow = lo; riskMid = mid;
    }

    function decode(uint256 raw) public pure returns (int256) {
        require(raw < FIELD, "not a field element");
        return raw > FIELD / 2 ? -int256(FIELD - raw) : int256(raw);
    }

    function submitScore(bytes calldata proof, uint256[] calldata instances,
                         bytes32[] calldata vka) external returns (uint8)
    {
        require(instances.length >= 1, "no instances");
        bytes32 ph = keccak256(proof);
        require(!usedProof[ph], "proof replay");
        require(verifier.verifyProof(proof, instances, vka), "invalid proof");
        usedProof[ph] = true;
        int256 s = decode(instances[0]);
        uint8 t = s <= riskLow ? 3 : (s <= riskMid ? 2 : 1);
        score[msg.sender] = s; tier[msg.sender] = t;
        emit ScoreAccepted(msg.sender, s, t, ph);
        return t;
    }

    function collateralBps(address who) external view returns (uint16) {
        uint8 t = tier[who];
        if (t == 3) return 12000;
        if (t == 2) return 15000;
        if (t == 1) return 20000;
        return 25000;
    }

    function setModel(address v, bytes32 c) external onlyOwner {
        verifier = IReusableVerifier(v); modelCommitment = c;
    }
}
