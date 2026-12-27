import { parseCertificateId } from "../certificates.js";
import { $ } from "../dom.js";
import { publicPage } from "../layout.js";
import { handleLookup } from "../lookup.js";

publicPage();
handleLookup($("#lookup"));

const video = $("#video");
const button = $("#camera");
const message = $("#scan-message");
const canvas = document.createElement("canvas");
const context = canvas.getContext("2d", { willReadFrequently: true });
let stream = null;

/** Read a QR code from a video or image. Opens the result page on success. */
function decode(source, width, height) {
  canvas.width = width;
  canvas.height = height;
  context.fillStyle = "#fff"; // transparent images would otherwise turn black
  context.fillRect(0, 0, width, height);
  context.drawImage(source, 0, 0, width, height);
  const code = jsQR(context.getImageData(0, 0, width, height).data, width, height);
  if (!code) return false;
  // Only the ID is used: a QR code pointing to another website is never followed.
  const id = parseCertificateId(code.data);
  if (!id) {
    message.textContent = "This QR code does not contain a CertiChain certificate.";
    return false;
  }
  stop();
  location.assign(`/verify/${id}?src=qr`);
  return true;
}

function stop() {
  stream?.getTracks().forEach((track) => track.stop());
  stream = null;
  video.hidden = true;
  $("#scanner-hint").hidden = false;
  button.textContent = "Start camera";
}

function scan() {
  if (!stream) return;
  if (video.readyState >= video.HAVE_ENOUGH_DATA && decode(video, video.videoWidth, video.videoHeight)) return;
  requestAnimationFrame(scan);
}

button.addEventListener("click", async () => {
  message.textContent = "";
  if (stream) return stop();
  if (!navigator.mediaDevices) {
    message.textContent = "The camera only works over https or on localhost. Read the code from an image, or type the ID.";
    return;
  }
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
    video.srcObject = stream;
    await video.play();
    video.hidden = false;
    $("#scanner-hint").hidden = true;
    button.textContent = "Stop camera";
    scan();
  } catch {
    stop();
    message.textContent = "The camera could not be opened. Allow access to it, read the code from an image, or type the ID.";
  }
});

$("#qr-image").addEventListener("change", async (event) => {
  const [file] = event.target.files;
  event.target.value = "";
  if (!file) return;
  message.textContent = "";
  try {
    const image = await createImageBitmap(file);
    const scale = Math.min(1, 1600 / Math.max(image.width, image.height));
    if (!decode(image, Math.round(image.width * scale), Math.round(image.height * scale)) && !message.textContent) {
      message.textContent = "No QR code was found in this image. Try a sharper or closer picture.";
    }
  } catch {
    message.textContent = "This file is not an image the browser can read.";
  }
});
