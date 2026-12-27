// Deploys CertificateRegistry and writes its address and ABI for the backend.
// Skips deployment when the recorded contract is still live, unless FORCE_DEPLOY=1.
const fs = require("fs");
const path = require("path");
const { ethers, network, artifacts } = require("hardhat");

async function main() {
  const file = process.env.DEPLOYMENT_FILE || path.join(__dirname, "..", "deployments", `${network.name}.json`);
  const { chainId } = await ethers.provider.getNetwork();

  if (fs.existsSync(file) && process.env.FORCE_DEPLOY !== "1") {
    const previous = JSON.parse(fs.readFileSync(file, "utf8"));
    if ((await ethers.provider.getCode(previous.address)) !== "0x") {
      console.log(`CertificateRegistry already deployed at ${previous.address}`);
      return;
    }
  }

  const [deployer] = await ethers.getSigners();
  const registry = await ethers.deployContract("CertificateRegistry");
  await registry.waitForDeployment();
  const receipt = await registry.deploymentTransaction().wait();
  const { abi } = await artifacts.readArtifact("CertificateRegistry");

  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(
    file,
    JSON.stringify(
      {
        contract: "CertificateRegistry",
        address: await registry.getAddress(),
        chainId: Number(chainId),
        owner: deployer.address,
        transactionHash: receipt.hash,
        blockNumber: receipt.blockNumber,
        abi,
      },
      null,
      2
    )
  );
  console.log(`CertificateRegistry deployed at ${await registry.getAddress()} (block ${receipt.blockNumber})`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
