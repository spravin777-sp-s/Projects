/**
 * Image compression utility (Part N.6) — compresses scan images before upload
 * for low-bandwidth conditions.
 *
 * Uses the Canvas API to resize + recompress images to JPEG at a target quality.
 * This dramatically reduces upload size (a 5MB phone photo → ~100KB) without
 * losing the detail the scanner needs for disease detection.
 *
 * Falls back gracefully: if canvas is unavailable (very old browser), returns
 * the original file unchanged.
 */

const MAX_DIMENSION = 1280; // max width/height in pixels
const JPEG_QUALITY = 0.7;   // 70% quality — good balance for crop photos

export async function compressImage(file, { maxDimension = MAX_DIMENSION, quality = JPEG_QUALITY } = {}) {
  // Only compress raster images
  if (!file.type.startsWith("image/") || file.type === "image/svg+xml") {
    return file;
  }

  // If already small enough, skip compression
  if (file.size < 150_000) {
    return file;
  }

  try {
    const bitmap = await createImageBitmap(file);
    let { width, height } = bitmap;

    // Scale down if larger than max dimension (preserve aspect ratio)
    if (width > maxDimension || height > maxDimension) {
      const scale = maxDimension / Math.max(width, height);
      width = Math.round(width * scale);
      height = Math.round(height * scale);
    }

    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(bitmap, 0, 0, width, height);

    const blob = await new Promise((resolve) =>
      canvas.toBlob(resolve, "image/jpeg", quality)
    );

    if (!blob || blob.size >= file.size) {
      // If compression didn't help, return original
      return file;
    }

    // Return a new File with .jpg extension
    const compressedName = file.name.replace(/\.[^.]+$/, "") + ".jpg";
    return new File([blob], compressedName, { type: "image/jpeg" });
  } catch (e) {
    // Canvas/Bitmap unavailable — return original
    return file;
  }
}

/**
 * Convert a File to a base64 string (for the JSON upload path).
 */
export function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result;
      // Strip the data URL prefix: "data:image/jpeg;base64,..."
      const base64 = result.includes(",") ? result.split(",")[1] : result;
      resolve(base64);
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}
