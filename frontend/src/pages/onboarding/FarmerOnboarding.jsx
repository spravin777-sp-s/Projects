import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { completeFarmerOnboarding, listCrops } from "../../api/endpoints";

export default function FarmerOnboarding() {
  const { refreshUser } = useAuth();
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [crops, setCrops] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const [location, setLocation] = useState({ latitude: null, longitude: null, label: "", skipped: false });
  const [crop, setCrop] = useState(null);

  useEffect(() => {
    listCrops().then((d) => setCrops(d.crops)).catch(() => setError("Could not load crop list."));
  }, []);

  const getGPS = () => {
    setError("");
    if (!navigator.geolocation) {
      setError("Geolocation not available. You can skip this step.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocation({
          latitude: pos.coords.latitude,
          longitude: pos.coords.longitude,
          label: `GPS pin (${pos.coords.latitude.toFixed(4)}, ${pos.coords.longitude.toFixed(4)})`,
          skipped: false,
        });
        setStep(3);
      },
      () => setError("Could not get location. You can drop a pin manually or skip."),
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  const skipLocation = () => {
    setLocation({ ...location, skipped: true });
    setStep(3);
  };

  const finish = async () => {
    setError("");
    setBusy(true);
    try {
      await completeFarmerOnboarding({
        latitude: location.skipped ? null : location.latitude,
        longitude: location.skipped ? null : location.longitude,
        location_label: location.skipped ? null : location.label,
        crop,
      });
      await refreshUser();
      navigate("/farmer");
    } catch (err) {
      setError(err.response?.data?.error || "Could not complete onboarding.");
      setBusy(false);
    }
  };

  return (
    <div className="center-screen">
      <div className="card">
        <div className="steps">
          <span className={`step-pill ${step >= 1 ? "done" : ""}`} />
          <span className={`step-pill ${step === 2 ? "active" : step > 2 ? "done" : ""}`} />
          <span className={`step-pill ${step === 3 ? "active" : ""}`} />
        </div>

        {step === 1 && (
          <>
            <h1>Welcome, let's set up your farm</h1>
            <p className="sub">This takes under two minutes. First, where's your land?</p>
            <button className="btn" onClick={getGPS}>Use my current location (GPS)</button>
            <button className="btn secondary" style={{ marginTop: 10 }} onClick={skipLocation}>
              Skip for now (approximate is fine)
            </button>
            {location.latitude && (
              <p className="step-label" style={{ marginTop: 12 }}>
                Pinned: {location.label}
              </p>
            )}
            {error && <div className="error">{error}</div>}
          </>
        )}

        {step === 3 && (
          <>
            <h1>What's growing there right now?</h1>
            <p className="sub">Pick one crop — we'll pull live weather for your land and build your first farm brief.</p>
            <div className="crop-grid">
              {crops.map((c) => (
                <button key={c} className={`crop-chip ${crop === c ? "selected" : ""}`} onClick={() => setCrop(c)}>
                  {c}
                </button>
              ))}
            </div>
            <button
              className="btn secondary"
              style={{ width: "100%", marginTop: 4 }}
              onClick={() => setCrop("not_sure")}
            >
              {crop === "not_sure" ? "✓ Not sure yet" : "Not sure yet"}
            </button>
            {error && <div className="error">{error}</div>}
            <button className="btn" style={{ marginTop: 16 }} disabled={!crop || busy} onClick={finish}>
              {busy ? "Building your dashboard…" : "Finish & go to dashboard"}
            </button>
            <button className="btn secondary" style={{ marginTop: 8 }} onClick={() => setStep(1)}>
              Back
            </button>
          </>
        )}
      </div>
    </div>
  );
}
