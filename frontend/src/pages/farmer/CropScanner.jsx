import { useEffect, useState, useCallback, useRef } from "react";
import { uploadScan, listScans, confirmScan, followUpScan } from "../../api/endpoints";
import { compressImage, fileToBase64 } from "../../utils/imageCompress.js";
import { isOnline, enqueueAction } from "../../utils/offlineQueue.js";

const PRIORITY_COLORS = { low: "var(--green-500)", medium: "var(--amber)", high: "var(--red)" };

function healthColor(score) {
  if (score >= 80) return "var(--green-700)";
  if (score >= 60) return "var(--amber)";
  return "var(--red)";
}

export default function CropScanner() {
  const [scans, setScans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [selectedFile, setSelectedFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [cropName, setCropName] = useState("tomato");
  const [confirming, setConfirming] = useState(null);
  const [followUp, setFollowUp] = useState(null);
  const fileRef = useRef(null);

  const load = useCallback(() => {
    setLoading(true);
    listScans().then(setScans).finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleFile = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSelectedFile(file);
    const reader = new FileReader();
    reader.onload = (ev) => setPreview(ev.target.result);
    reader.readAsDataURL(file);
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) { setError("Select a photo first"); return; }
    setUploading(true);
    setError("");
    try {
      // Compress image before upload (Part N.6 — low-bandwidth optimization)
      const compressed = await compressImage(selectedFile);
      const base64 = await fileToBase64(compressed);

      // If offline, queue the upload for when connectivity returns (Part N.6)
      if (!isOnline()) {
        enqueueAction("post", "/scan", {
          image_base64: base64,
          image_mime: compressed.type,
          crop_name: cropName,
        }, `Scan upload: ${cropName}`);
        setError("You're offline. Scan saved and will upload automatically when you reconnect.");
        setSelectedFile(null);
        setPreview(null);
        if (fileRef.current) fileRef.current.value = "";
        setUploading(false);
        return;
      }

      await uploadScan({
        image_base64: base64,
        image_mime: compressed.type,
        crop_name: cropName,
      });
      setSelectedFile(null);
      setPreview(null);
      if (fileRef.current) fileRef.current.value = "";
      load();
    } catch (err) {
      setError(err.response?.data?.error || "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleConfirm = async (id, confirmation) => {
    await confirmScan(id, confirmation);
    setConfirming(null);
    load();
  };

  const handleFollowUp = async (id, result) => {
    await followUpScan(id, result);
    setFollowUp(null);
    load();
  };

  if (loading) return <p className="muted">Loading scans…</p>;

  return (
    <div>
      <h1 className="page-title">Crop Scanner</h1>
      <p className="page-sub">Scan your crop to get a health assessment. Always decision support, never a guaranteed diagnosis.</p>

      {/* Upload */}
      <form className="panel" onSubmit={handleUpload} style={{ marginBottom: 16 }}>
        <h3>Scan a Crop</h3>
        <div className="scan-upload-row">
          <div className="scan-preview">
            {preview ? (
              <img src={preview} alt="preview" style={{ maxWidth: "100%", maxHeight: 200, borderRadius: 8 }} />
            ) : (
              <div className="scan-placeholder">📷 No photo selected</div>
            )}
          </div>
          <div className="scan-form-fields">
            <div className="field">
              <label>Select photo</label>
              <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" onChange={handleFile} />
            </div>
            <div className="field">
              <label>Crop</label>
              <select value={cropName} onChange={(e) => setCropName(e.target.value)}>
                {["tomato", "corn", "apple", "cashew", "wheat", "rice", "other"].map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <button className="btn" type="submit" disabled={uploading || !selectedFile} style={{ width: "auto" }}>
              {uploading ? "Analyzing…" : "Scan Crop"}
            </button>
            {error && <p className="error">{error}</p>}
          </div>
        </div>
      </form>

      {/* History */}
      <div className="panel">
        <h3>Scan History ({scans.length})</h3>
        {scans.length === 0 ? (
          <p className="empty">No scans yet. Upload a photo to get your first crop health assessment.</p>
        ) : (
          <ul className="list">
            {scans.map((scan) => (
              <li key={scan.id} className="scan-item">
                <div className="scan-item-main">
                  <div className="scan-health" style={{ color: healthColor(scan.health_score) }}>
                    {scan.health_score != null ? Math.round(scan.health_score) : "—"}%
                  </div>
                  <div>
                    <strong style={{ textTransform: "capitalize" }}>{scan.crop_name || "Unknown crop"}</strong>
                    {scan.detected_issue && scan.detected_issue !== "healthy" && (
                      <span style={{ marginLeft: 8, color: PRIORITY_COLORS[scan.priority] || "var(--neutral-500)" }}>
                        ● {scan.detected_issue.replace(/_/g, " ")}
                      </span>
                    )}
                    <div className="muted" style={{ fontSize: 12, marginTop: 2 }}>
                      confidence {scan.confidence != null ? Math.round(scan.confidence * 100) : "—"}% · {scan.priority} priority
                    </div>
                    {scan.detected_issue && scan.detected_issue !== "healthy" && (
                      <div style={{ fontSize: 13, marginTop: 4 }}>→ {scan.recommended_action}</div>
                    )}
                    <div className="muted" style={{ fontSize: 11, marginTop: 4 }}>
                      {new Date(scan.created_at).toLocaleString("en-IN")} · {scan.status}
                      {scan.farmer_confirmation && ` · ${scan.farmer_confirmation}`}
                    </div>
                    {scan.farmer_note && <div className="muted" style={{ fontSize: 12 }}>Note: {scan.farmer_note}</div>}
                    {scan.follow_up_result && <div className="muted" style={{ fontSize: 12 }}>Follow-up: {scan.follow_up_result}</div>}
                  </div>
                </div>

                {/* Actions */}
                <div className="scan-actions">
                  {scan.status === "analyzed" && !confirming && (
                    <>
                      <button className="btn" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }} onClick={() => handleConfirm(scan.id, "confirmed")}>✓ Confirm</button>
                      <button className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }} onClick={() => setConfirming(scan.id)}>✕ Deny</button>
                    </>
                  )}
                  {confirming === scan.id && (
                    <ConfirmForm onConfirm={(note) => handleConfirmWithNote(scan.id, "denied", note)} onCancel={() => setConfirming(null)} />
                  )}
                  {scan.status === "confirmed" && !followUp && !scan.follow_up_result && (
                    <button className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }} onClick={() => setFollowUp(scan.id)}>Log follow-up</button>
                  )}
                  {followUp === scan.id && (
                    <FollowUpForm onSubmit={(result) => handleFollowUp(scan.id, result)} onCancel={() => setFollowUp(null)} />
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="panel muted" style={{ marginTop: 16 }}>
        <p className="muted" style={{ fontSize: 13 }}>
          AI screening is not a definitive diagnosis. Always inspect the plant and consult an agricultural professional if symptoms persist.
          Each scan contributes to longitudinal crop-health intelligence for your farm.
        </p>
      </div>
    </div>
  );

  function handleConfirmWithNote(id, confirmation, note) {
    confirmScan(id, confirmation, note).then(() => { setConfirming(null); load(); });
  }
}

function ConfirmForm({ onConfirm, onCancel }) {
  const [note, setNote] = useState("");
  return (
    <div className="inline-form">
      <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="What did you see?" style={{ fontSize: 13 }} />
      <button className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }} onClick={() => onConfirm(note)}>Submit</button>
      <button className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }} onClick={onCancel}>Cancel</button>
    </div>
  );
}

function FollowUpForm({ onSubmit, onCancel }) {
  const [result, setResult] = useState("");
  return (
    <div className="inline-form" style={{ flexDirection: "column", alignItems: "stretch" }}>
      <input value={result} onChange={(e) => setResult(e.target.value)} placeholder="What happened after the recommended action?" />
      <div style={{ display: "flex", gap: 6 }}>
        <button className="btn" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }} onClick={() => onSubmit(result)}>Save</button>
        <button className="btn secondary" style={{ width: "auto", padding: "6px 10px", fontSize: 13 }} onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}
