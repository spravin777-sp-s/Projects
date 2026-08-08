import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { motion, useScroll, useTransform } from "framer-motion";
import { useAuth } from "../context/AuthContext";
import { useLiteMode } from "../context/LiteModeContext";

/**
 * Public Home (Part B.3) — the cinematic entry point.
 *
 * Sky-to-soil scroll treatment: weather layers → crop growth → market movement
 * as sequential cinematic beats. The Weather Globe is the signature centerpiece
 * for the /weather preview; here the hero uses a layered animated landscape.
 *
 * In Lite mode, animations are replaced with static equivalents (Part N.6).
 */
export default function PublicHome() {
  const { user } = useAuth();
  const { lite } = useLiteMode();
  const dest = user
    ? user.role === "farmer"
      ? "/farmer"
      : user.role === "company"
      ? "/company"
      : "/"
    : "/auth/register";

  const containerRef = useRef(null);
  const { scrollYProgress } = useScroll({ target: containerRef });
  const skyY = useTransform(scrollYProgress, [0, 1], ["0%", "-30%"]);
  const cropY = useTransform(scrollYProgress, [0, 1], ["0%", "20%"]);
  const heroOpacity = useTransform(scrollYProgress, [0, 0.15, 0.3], [1, 1, 0]);

  return (
    <div ref={containerRef} className="public-home">
      {/* === Cinematic Hero === */}
      <section className="hero-section">
        {lite ? (
          <StaticHero dest={dest} user={user} />
        ) : (
          <motion.div className="hero-layers" style={{ opacity: heroOpacity }}>
            <motion.div className="hero-sky" style={{ y: skyY }}>
              <div className="hero-sun-glow" />
              <div className="hero-cloud cloud-1" />
              <div className="hero-cloud cloud-2" />
              <div className="hero-cloud cloud-3" />
            </motion.div>
            <motion.div className="hero-fields" style={{ y: cropY }}>
              <div className="hero-field-row row-1" />
              <div className="hero-field-row row-2" />
              <div className="hero-field-row row-3" />
            </motion.div>
            <HeroContent dest={dest} user={user} />
          </motion.div>
        )}
      </section>

      {/* === Cinematic scroll beats: Weather → Crops → Market === */}
      {!lite && (
        <>
          <ScrollBeat
            index="01"
            title="Weather Intelligence"
            subtitle="Real-time weather data that doesn't just report — it tells you what to do."
            color="#1f7a8c"
            icon="🌦"
          />
          <ScrollBeat
            index="02"
            title="Crop Health Scanning"
            subtitle="Point your camera at any crop. Get instant AI-powered health analysis and disease screening."
            color="#2e9b5e"
            icon="🌱"
          />
          <ScrollBeat
            index="03"
            title="Market Intelligence"
            subtitle="Track crop prices, spot selling opportunities, and know when to harvest for maximum profit."
            color="#c9821a"
            icon="📈"
          />
        </>
      )}

      {/* === Phase indicator === */}
      <section className="public-phase-bar">
        <p>Phase 5 · Cinematic & Polish — Weather Globe, gamification, offline-first</p>
        <div className="public-phase-links">
          <Link to="/weather" className="public-phase-link">Weather Preview →</Link>
        </div>
      </section>
    </div>
  );
}

function HeroContent({ dest, user }) {
  return (
    <div className="hero-content">
      <motion.div
        className="brand"
        style={{ justifyContent: "center", color: "#fff", fontSize: 20, marginBottom: 16 }}
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
      >
        <span className="brand-mark" /> CropTech Console
      </motion.div>
      <motion.h1
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: 0.1 }}
      >
        The Intelligence Behind Better Farming.
      </motion.h1>
      <motion.p
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: 0.2 }}
      >
        Real-time agricultural intelligence that helps farmers understand their land,
        protect their crops, manage their money and make better decisions.
      </motion.p>
      <motion.div
        className="hero-ctas"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: 0.3 }}
      >
        <Link to={dest} className="btn hero-cta-primary">
          {user ? "Go to Dashboard" : "Start Your Farm"}
        </Link>
        {!user && (
          <Link to="/auth/login" className="btn hero-cta-secondary">
            Log In
          </Link>
        )}
      </motion.div>
    </div>
  );
}

function StaticHero({ dest, user }) {
  return (
    <div className="hero-static">
      <div className="hero-content">
        <div className="brand" style={{ justifyContent: "center", color: "#fff", fontSize: 20, marginBottom: 16 }}>
          <span className="brand-mark" /> CropTech Console
        </div>
        <h1>The Intelligence Behind Better Farming.</h1>
        <p>
          Real-time agricultural intelligence that helps farmers understand their land,
          protect their crops, manage their money and make better decisions.
        </p>
        <div className="hero-ctas">
          <Link to={dest} className="btn hero-cta-primary">
            {user ? "Go to Dashboard" : "Start Your Farm"}
          </Link>
          {!user && (
            <Link to="/auth/login" className="btn hero-cta-secondary">Log In</Link>
          )}
        </div>
      </div>
    </div>
  );
}

function ScrollBeat({ index, title, subtitle, color, icon }) {
  const ref = useRef(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const observer = new IntersectionObserver(
      ([entry]) => entry.isIntersecting && setVisible(true),
      { threshold: 0.3 }
    );
    if (ref.current) observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);

  return (
    <section ref={ref} className="scroll-beat" style={{ "--beat-color": color }}>
      <motion.div
        className="scroll-beat-content"
        initial={{ opacity: 0, x: -40 }}
        animate={visible ? { opacity: 1, x: 0 } : {}}
        transition={{ duration: 0.6 }}
      >
        <span className="beat-index">{index}</span>
        <span className="beat-icon">{icon}</span>
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </motion.div>
      <motion.div
        className="scroll-beat-visual"
        style={{ background: `linear-gradient(135deg, ${color}22, ${color}44)` }}
        initial={{ opacity: 0, scale: 0.8 }}
        animate={visible ? { opacity: 1, scale: 1 } : {}}
        transition={{ duration: 0.6, delay: 0.2 }}
      >
        <div className="beat-circle" style={{ borderColor: color }} />
      </motion.div>
    </section>
  );
}
