const { expect } = require("chai");
const { ethers } = require("hardhat");
const { loadFixture } = require("@nomicfoundation/hardhat-network-helpers");
const { anyValue } = require("@nomicfoundation/hardhat-chai-matchers/withArgs");

const ID = "0x3f2b8c1ad4e64f0a9b7c2d1e5f6a7b8c";
const OTHER_ID = "0x00112233445566778899aabbccddeeff";
const HASH = ethers.sha256(ethers.toUtf8Bytes("diploma.pdf"));
const TAMPERED = ethers.sha256(ethers.toUtf8Bytes("diploma-edited.pdf"));
const Status = { NotFound: 0n, Valid: 1n, HashMismatch: 2n, Revoked: 3n };

describe("CertificateRegistry", () => {
  async function deploy() {
    const [owner, university, otherUniversity, stranger] = await ethers.getSigners();
    const registry = await ethers.deployContract("CertificateRegistry");
    await registry.authorizeUniversity(university.address);
    await registry.authorizeUniversity(otherUniversity.address);
    return { registry, owner, university, otherUniversity, stranger };
  }

  async function deployWithCertificate() {
    const context = await deploy();
    await context.registry.connect(context.university).registerCertificate(ID, HASH);
    return context;
  }

  describe("university authorization", () => {
    it("lets the owner authorize a university", async () => {
      const { registry, stranger } = await loadFixture(deploy);
      await expect(registry.authorizeUniversity(stranger.address))
        .to.emit(registry, "UniversityAuthorized")
        .withArgs(stranger.address);
      expect(await registry.isAuthorizedUniversity(stranger.address)).to.equal(true);
    });

    it("rejects authorization by anyone else", async () => {
      const { registry, university, stranger } = await loadFixture(deploy);
      await expect(registry.connect(university).authorizeUniversity(stranger.address))
        .to.be.revertedWithCustomError(registry, "OwnableUnauthorizedAccount")
        .withArgs(university.address);
      await expect(
        registry.connect(stranger).deauthorizeUniversity(university.address)
      ).to.be.revertedWithCustomError(registry, "OwnableUnauthorizedAccount");
    });

    it("rejects the zero address, repeats and unknown universities", async () => {
      const { registry, university, stranger } = await loadFixture(deploy);
      await expect(registry.authorizeUniversity(ethers.ZeroAddress)).to.be.revertedWithCustomError(
        registry,
        "InvalidAddress"
      );
      await expect(registry.authorizeUniversity(university.address)).to.be.revertedWithCustomError(
        registry,
        "UniversityAlreadyAuthorized"
      );
      await expect(registry.deauthorizeUniversity(stranger.address)).to.be.revertedWithCustomError(
        registry,
        "NotAuthorizedUniversity"
      );
    });

    it("stops a deauthorized university but keeps its certificates verifiable", async () => {
      const { registry, university } = await loadFixture(deployWithCertificate);
      await expect(registry.deauthorizeUniversity(university.address)).to.emit(registry, "UniversityDeauthorized");
      await expect(
        registry.connect(university).registerCertificate(OTHER_ID, TAMPERED)
      ).to.be.revertedWithCustomError(registry, "NotAuthorizedUniversity");
      await expect(registry.connect(university).revokeCertificate(ID)).to.be.revertedWithCustomError(
        registry,
        "NotAuthorizedUniversity"
      );
      expect(await registry.verifyCertificate(ID, HASH)).to.equal(Status.Valid);
    });
  });

  describe("registration", () => {
    it("registers a certificate and emits an event", async () => {
      const { registry, university } = await loadFixture(deploy);
      await expect(registry.connect(university).registerCertificate(ID, HASH))
        .to.emit(registry, "CertificateRegistered")
        .withArgs(ID, HASH, university.address, anyValue);
      expect(await registry.isRegistered(ID)).to.equal(true);
      expect(await registry.totalCertificates()).to.equal(1n);
      expect(await registry.certificateIdOf(HASH)).to.equal(ID);
    });

    it("rejects a duplicate certificate ID", async () => {
      const { registry, university } = await loadFixture(deployWithCertificate);
      await expect(registry.connect(university).registerCertificate(ID, TAMPERED))
        .to.be.revertedWithCustomError(registry, "CertificateAlreadyRegistered")
        .withArgs(ID);
    });

    it("rejects a document that is already registered, even by another university", async () => {
      const { registry, university, otherUniversity } = await loadFixture(deployWithCertificate);
      for (const signer of [university, otherUniversity]) {
        await expect(registry.connect(signer).registerCertificate(OTHER_ID, HASH))
          .to.be.revertedWithCustomError(registry, "DocumentAlreadyRegistered")
          .withArgs(HASH);
      }
    });

    it("rejects an unauthorized wallet, including the contract owner", async () => {
      const { registry, owner, stranger } = await loadFixture(deploy);
      for (const signer of [owner, stranger]) {
        await expect(registry.connect(signer).registerCertificate(ID, HASH))
          .to.be.revertedWithCustomError(registry, "NotAuthorizedUniversity")
          .withArgs(signer.address);
      }
    });

    it("rejects an empty ID or hash", async () => {
      const { registry, university } = await loadFixture(deploy);
      await expect(
        registry.connect(university).registerCertificate("0x" + "00".repeat(16), HASH)
      ).to.be.revertedWithCustomError(registry, "InvalidCertificateId");
      await expect(
        registry.connect(university).registerCertificate(ID, ethers.ZeroHash)
      ).to.be.revertedWithCustomError(registry, "InvalidDocumentHash");
    });
  });

  describe("retrieval and verification", () => {
    it("returns the registered data", async () => {
      const { registry, university } = await loadFixture(deployWithCertificate);
      const certificate = await registry.getCertificate(ID);
      expect(certificate.documentHash).to.equal(HASH);
      expect(certificate.issuer).to.equal(university.address);
      expect(certificate.issuedAt).to.be.greaterThan(0n);
      expect(certificate.revoked).to.equal(false);
      expect(certificate.revokedAt).to.equal(0n);
    });

    it("reports valid, mismatched and unknown certificates", async () => {
      const { registry } = await loadFixture(deployWithCertificate);
      expect(await registry.verifyCertificate(ID, HASH)).to.equal(Status.Valid);
      expect(await registry.verifyCertificate(ID, TAMPERED)).to.equal(Status.HashMismatch);
      expect(await registry.verifyCertificate(OTHER_ID, HASH)).to.equal(Status.NotFound);
    });

    it("reverts when reading an unknown certificate", async () => {
      const { registry } = await loadFixture(deploy);
      await expect(registry.getCertificate(ID)).to.be.revertedWithCustomError(registry, "CertificateNotFound");
      await expect(registry.isRevoked(ID)).to.be.revertedWithCustomError(registry, "CertificateNotFound");
    });
  });

  describe("revocation", () => {
    it("lets the issuer revoke, and verification then reports it", async () => {
      const { registry, university } = await loadFixture(deployWithCertificate);
      expect(await registry.isRevoked(ID)).to.equal(false);
      await expect(registry.connect(university).revokeCertificate(ID))
        .to.emit(registry, "CertificateRevoked")
        .withArgs(ID, university.address, anyValue);
      expect(await registry.isRevoked(ID)).to.equal(true);
      expect(await registry.totalRevoked()).to.equal(1n);
      expect((await registry.getCertificate(ID)).revokedAt).to.be.greaterThan(0n);
      expect(await registry.verifyCertificate(ID, HASH)).to.equal(Status.Revoked);
      expect(await registry.verifyCertificate(ID, TAMPERED)).to.equal(Status.Revoked);
    });

    it("rejects revocation by another university, a stranger or the owner", async () => {
      const { registry, owner, otherUniversity, stranger } = await loadFixture(deployWithCertificate);
      await expect(registry.connect(otherUniversity).revokeCertificate(ID)).to.be.revertedWithCustomError(
        registry,
        "NotCertificateIssuer"
      );
      for (const signer of [stranger, owner]) {
        await expect(registry.connect(signer).revokeCertificate(ID)).to.be.revertedWithCustomError(
          registry,
          "NotAuthorizedUniversity"
        );
      }
    });

    it("rejects revoking twice, revoking the unknown and re-registering after revocation", async () => {
      const { registry, university } = await loadFixture(deployWithCertificate);
      const asUniversity = registry.connect(university);
      await asUniversity.revokeCertificate(ID);
      await expect(asUniversity.revokeCertificate(ID)).to.be.revertedWithCustomError(
        registry,
        "CertificateAlreadyRevoked"
      );
      await expect(asUniversity.revokeCertificate(OTHER_ID)).to.be.revertedWithCustomError(
        registry,
        "CertificateNotFound"
      );
      await expect(asUniversity.registerCertificate(OTHER_ID, HASH)).to.be.revertedWithCustomError(
        registry,
        "DocumentAlreadyRegistered"
      );
    });
  });
});
