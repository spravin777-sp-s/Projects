import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { useLiteMode } from "../context/LiteModeContext";

/**
 * Public Weather Preview (Part B.4) — features the Weather Globe as the
 * signature centerpiece. This is the one visual genuinely unique to the
 * product, and it doubles as marketing material.
 *
 * No auth required — this is a public page. Shows a demo globe with sample
 * weather data. The real per-farm globe lives in the authenticated Weather Center.
 */
export default function WeatherPreview() {
  const { lite } = useLiteMode();

  return (
    <div className="public-weather-preview">
      <div className="preview-nav">
        <Link to="/" className="back-link">← Back to CropTech</Link>
      </div>

      <section className="preview-hero">
        <motion.h1
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
        >
          🌍 Weather Globe
        </motion.h1>
        <motion.p
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.1 }}
        >
          A cinematic 3D weather visualization that drills from globe to your farm plot.
          The one view in the product that's genuinely unique — not a generic weather-app map.
        </motion.p>
      </section>

      <section className="preview-globe-section">
        {lite ? (
          <div className="preview-globe-static">
            <div className="static-globe-placeholder">
              <span className="globe-emoji-large">🌍</span>
              <p className="muted">Lite mode — 3D globe disabled. Enable in Weather Center.</p>
            </div>
          </div>
        ) : (
          <div className="preview-globe-demo">
            <DemoGlobe />
          </div>
        )}
      </section>

      <section className="preview-features">
        <div className="preview-feature">
          <span className="feature-icon">🌧</span>
          <h3>Layered Weather</h3>
          <p>Rainfall, temperature, wind, and drought risk as animated overlays on a 3D globe.</p>
        </div>
        <div className="preview-feature">
          <span className="feature-icon">🔍</span>
          <h3>Drill-Down</h3>
          <p>Globe → region → district → farm plot. Each zoom is a smooth cinematic transition.</p>
        </div>
        <div className="preview-feature">
          <span className="feature-icon">📡</span>
          <h3>Real-Time Data</h3>
          <p>Fed from the Weather Service — the same data that powers your daily AI brief.</p>
        </div>
        <div className="preview-feature">
          <span className="feature-icon">📶</span>
          <h3>Offline-Friendly</h3>
          <p>Falls back to a flat 2D map on low-end devices or poor connectivity. Never the only way.</p>
        </div>
      </section>

      <section className="preview-cta">
        <Link to="/auth/register" className="btn hero-cta-primary">
          Start Your Farm →
        </Link>
      </section>
    </div>
  );
}

function DemoGlobe() {
  return (
    <div className="demo-globe-wrap">
      <div className="demo-globe-sphere">
        <div className="demo-globe-rotate" />
        <div className="demo-globe-marker" />
      </div>
      <p className="muted demo-globe-caption">
        Interactive 3D globe available in the authenticated Weather Center. Drag to rotate, scroll to zoom.
      </p>
    </div>
  );
}
