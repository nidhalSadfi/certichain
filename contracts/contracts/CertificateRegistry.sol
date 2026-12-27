// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";
import {Ownable2Step} from "@openzeppelin/contracts/access/Ownable2Step.sol";

/// @title CertificateRegistry
/// @notice Records the SHA-256 hash of academic certificates issued by authorized universities.
/// @dev Holds no personal data. A certificate ID is the 16 bytes of the UUID used off-chain.
contract CertificateRegistry is Ownable2Step {
    enum Status {
        NotFound,
        Valid,
        HashMismatch,
        Revoked
    }

    struct Certificate {
        bytes32 documentHash;
        address issuer;
        uint64 issuedAt;
        uint64 revokedAt; // 0 while the certificate is in force
    }

    mapping(address => bool) public isAuthorizedUniversity;
    mapping(bytes16 => Certificate) private _certificates;
    mapping(bytes32 => bytes16) private _idByHash;

    uint256 public totalCertificates;
    uint256 public totalRevoked;

    event UniversityAuthorized(address indexed university);
    event UniversityDeauthorized(address indexed university);
    event CertificateRegistered(
        bytes16 indexed certificateId,
        bytes32 indexed documentHash,
        address indexed issuer,
        uint256 issuedAt
    );
    event CertificateRevoked(bytes16 indexed certificateId, address indexed issuer, uint256 revokedAt);

    error NotAuthorizedUniversity(address caller);
    error NotCertificateIssuer(address caller);
    error UniversityAlreadyAuthorized(address university);
    error InvalidAddress();
    error InvalidCertificateId();
    error InvalidDocumentHash();
    error CertificateAlreadyRegistered(bytes16 certificateId);
    error DocumentAlreadyRegistered(bytes32 documentHash);
    error CertificateNotFound(bytes16 certificateId);
    error CertificateAlreadyRevoked(bytes16 certificateId);

    modifier onlyUniversity() {
        if (!isAuthorizedUniversity[msg.sender]) revert NotAuthorizedUniversity(msg.sender);
        _;
    }

    constructor() Ownable(msg.sender) {}

    // --- Administration ---

    function authorizeUniversity(address university) external onlyOwner {
        if (university == address(0)) revert InvalidAddress();
        if (isAuthorizedUniversity[university]) revert UniversityAlreadyAuthorized(university);
        isAuthorizedUniversity[university] = true;
        emit UniversityAuthorized(university);
    }

    /// @notice Stops a wallet from issuing or revoking. Certificates it already issued stay on record.
    function deauthorizeUniversity(address university) external onlyOwner {
        if (!isAuthorizedUniversity[university]) revert NotAuthorizedUniversity(university);
        isAuthorizedUniversity[university] = false;
        emit UniversityDeauthorized(university);
    }

    // --- Issuance and revocation ---

    function registerCertificate(bytes16 certificateId, bytes32 documentHash) external onlyUniversity {
        if (certificateId == bytes16(0)) revert InvalidCertificateId();
        if (documentHash == bytes32(0)) revert InvalidDocumentHash();
        if (_certificates[certificateId].issuer != address(0)) revert CertificateAlreadyRegistered(certificateId);
        if (_idByHash[documentHash] != bytes16(0)) revert DocumentAlreadyRegistered(documentHash);

        _certificates[certificateId] = Certificate({
            documentHash: documentHash,
            issuer: msg.sender,
            issuedAt: uint64(block.timestamp),
            revokedAt: 0
        });
        _idByHash[documentHash] = certificateId;
        totalCertificates += 1;

        emit CertificateRegistered(certificateId, documentHash, msg.sender, block.timestamp);
    }

    /// @notice Permanently revokes a certificate. Only the university that issued it can do so.
    function revokeCertificate(bytes16 certificateId) external onlyUniversity {
        Certificate storage certificate = _existing(certificateId);
        if (certificate.issuer != msg.sender) revert NotCertificateIssuer(msg.sender);
        if (certificate.revokedAt != 0) revert CertificateAlreadyRevoked(certificateId);

        certificate.revokedAt = uint64(block.timestamp);
        totalRevoked += 1;

        emit CertificateRevoked(certificateId, msg.sender, block.timestamp);
    }

    // --- Reading ---

    function getCertificate(
        bytes16 certificateId
    )
        external
        view
        returns (bytes32 documentHash, address issuer, uint256 issuedAt, bool revoked, uint256 revokedAt)
    {
        Certificate storage certificate = _existing(certificateId);
        return (
            certificate.documentHash,
            certificate.issuer,
            certificate.issuedAt,
            certificate.revokedAt != 0,
            certificate.revokedAt
        );
    }

    /// @notice Compares a freshly computed document hash with the registered one.
    /// @dev Revocation is reported first: a revoked certificate is never acceptable, whatever the document.
    function verifyCertificate(bytes16 certificateId, bytes32 documentHash) external view returns (Status) {
        Certificate storage certificate = _certificates[certificateId];
        if (certificate.issuer == address(0)) return Status.NotFound;
        if (certificate.revokedAt != 0) return Status.Revoked;
        if (certificate.documentHash != documentHash) return Status.HashMismatch;
        return Status.Valid;
    }

    function isRegistered(bytes16 certificateId) external view returns (bool) {
        return _certificates[certificateId].issuer != address(0);
    }

    function isRevoked(bytes16 certificateId) external view returns (bool) {
        return _existing(certificateId).revokedAt != 0;
    }

    function certificateIdOf(bytes32 documentHash) external view returns (bytes16) {
        return _idByHash[documentHash];
    }

    function _existing(bytes16 certificateId) private view returns (Certificate storage certificate) {
        certificate = _certificates[certificateId];
        if (certificate.issuer == address(0)) revert CertificateNotFound(certificateId);
    }
}
