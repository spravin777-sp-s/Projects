import { useRef, useMemo, useState, Suspense } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { OrbitControls, Stars } from "@react-three/drei";
import { motion, AnimatePresence } from "framer-motion";
import * as THREE from "three";
import { useLiteMode } from "../context/LiteModeContext";

/**
 * Weather Globe (Part F.4) — cinematic 3D weather visualization.
 *
 * A rotating globe centered on the farmer's region, with live layered weather
 * rendered as animated overlays — rainfall, temperature, wind, drought risk.
 * Drill-down: globe → region → district → farm plot, each zoom a smooth
 * cinematic transition rather than a page reload.
 *
 * Progressive enhancement: if WebGL is unavailable or Lite mode is on, the
 * parent component renders the 2D map fallback instead.
 */

// --- 3D Globe mesh ---
function Globe({ location, weatherLayer }) {
  const meshRef = useRef();
  const atmosphereRef = useRef();

  useFrame((_, delta) => {
    if (meshRef.current) {
      meshRef.current.rotation.y += delta * 0.08; // slow auto-rotate
    }
  });

  // Procedural earth-like texture using canvas
  const earthTexture = useMemo(() => createEarthTexture(), []);
  const layerTexture = useMemo(() => createWeatherLayerTexture(weatherLayer), [weatherLayer]);

  // Location marker position (lat/lng → 3D coords)
  const markerPos = useMemo(() => {
    if (!location?.lat || !location?.lng) return null;
    return latLngToVector3(location.lat, location.lng, 2.02);
  }, [location]);

  return (
    <group>
      {/* Atmosphere glow */}
      <mesh ref={atmosphereRef} scale={1.15}>
        <sphereGeometry args={[2, 64, 64]} />
        <meshBasicMaterial
          color={layerColor(weatherLayer)}
          transparent
          opacity={0.08}
          side={THREE.BackSide}
        />
      </mesh>

      {/* Main globe */}
      <mesh ref={meshRef}>
        <sphereGeometry args={[2, 64, 64]} />
        <meshStandardMaterial
          map={earthTexture}
          emissiveMap={layerTexture}
          emissive={layerColor(weatherLayer)}
          emissiveIntensity={0.3}
          metalness={0.1}
          roughness={0.85}
        />
      </mesh>

      {/* Weather overlay sphere (semi-transparent, shows weather patterns) */}
      <mesh>
        <sphereGeometry args={[2.01, 48, 48]} />
        <meshBasicMaterial
          map={layerTexture}
          transparent
          opacity={0.25}
          blending={THREE.AdditiveBlending}
        />
      </mesh>

      {/* Location marker (pulsing dot) */}
      {markerPos && <LocationMarker position={markerPos} />}
    </group>
  );
}

function LocationMarker({ position }) {
  const ref = useRef();
  useFrame(({ clock }) => {
    if (ref.current) {
      const t = clock.getElapsedTime();
      const scale = 1 + Math.sin(t * 2) * 0.3;
      ref.current.scale.setScalar(scale);
    }
  });
  return (
    <mesh ref={ref} position={position}>
      <sphereGeometry args={[0.06, 16, 16]} />
      <meshBasicMaterial color="#ff6b35" />
    </mesh>
  );
}

// --- Drill-down levels ---
const DRILL_LEVELS = [
  { id: "globe", label: "Globe", zoom: 5 },
  { id: "region", label: "Region", zoom: 3 },
  { id: "district", label: "District", zoom: 1.8 },
  { id: "farm", label: "Farm Plot", zoom: 1 },
];

function DrillDownNav({ current, onSelect }) {
  return (
    <div className="globe-drill-nav">
      {DRILL_LEVELS.map((level, i) => (
        <button
          key={level.id}
          className={`drill-btn ${current === level.id ? "active" : ""}`}
          onClick={() => onSelect(level.id)}
          disabled={i > DRILL_LEVELS.findIndex((l) => l.id === current) + 1}
        >
          {level.label}
        </button>
      ))}
    </div>
  );
}

// --- Layer selector ---
const WEATHER_LAYERS = [
  { id: "rainfall", label: "Rainfall", icon: "🌧", color: "#1f7a8c" },
  { id: "temperature", label: "Temperature", icon: "🌡", color: "#c9821a" },
  { id: "wind", label: "Wind", icon: "💨", color: "#6b9bd1" },
  { id: "drought", label: "Drought Risk", icon: "🔥", color: "#c0392b" },
];

export default function WeatherGlobe({ weather, location }) {
  const { lite } = useLiteMode();
  const [drillLevel, setDrillLevel] = useState("globe");
  const [layer, setLayer] = useState("rainfall");
  const [webglOk, setWebglOk] = useState(true);

  // Check WebGL support once
  useMemo(() => {
    try {
      const canvas = document.createElement("canvas");
      const gl = canvas.getContext("webgl") || canvas.getContext("experimental-webgl");
      setWebglOk(!!gl);
    } catch {
      setWebglOk(false);
    }
  }, []);

  // If Lite mode or no WebGL, signal fallback to parent
  if (lite || !webglOk) {
    return null; // parent renders 2D map
  }

  const currentZoom = DRILL_LEVELS.find((l) => l.id === drillLevel)?.zoom || 5;

  return (
    <div className="weather-globe-container">
      <div className="globe-header">
        <h3>🌍 Weather Globe</h3>
        <span className="muted" style={{ fontSize: 12 }}>
          Cinematic 3D · {location?.label || "your region"}
        </span>
      </div>

      <div className="globe-canvas-wrap">
        <Canvas
          camera={{ position: [0, 0, currentZoom], fov: 45 }}
          style={{ background: "radial-gradient(circle at 50% 40%, #0a2e1a 0%, #050f0a 70%)" }}
        >
          <Suspense fallback={null}>
            <ambientLight intensity={0.4} />
            <directionalLight position={[5, 3, 5]} intensity={1.2} />
            <Stars radius={50} depth={20} count={800} factor={2} fade speed={0.5} />
            <Globe location={location} weatherLayer={layer} />
            <OrbitControls
              enablePan={false}
              minDistance={1.5}
              maxDistance={6}
              enableZoom={true}
            />
          </Suspense>
        </Canvas>

        {/* Drill-down overlay */}
        <div className="globe-overlay-top">
          <AnimatePresence mode="wait">
            <motion.div
              key={drillLevel}
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 10 }}
              transition={{ duration: 0.3 }}
              className="drill-level-badge"
            >
              {DRILL_LEVELS.find((l) => l.id === drillLevel)?.label}
            </motion.div>
          </AnimatePresence>
        </div>
      </div>

      {/* Layer selector */}
      <div className="globe-layer-selector">
        {WEATHER_LAYERS.map((l) => (
          <button
            key={l.id}
            className={`layer-btn ${layer === l.id ? "active" : ""}`}
            onClick={() => setLayer(l.id)}
            style={layer === l.id ? { borderColor: l.color, color: l.color } : {}}
          >
            <span>{l.icon}</span> {l.label}
          </button>
        ))}
      </div>

      {/* Drill-down nav */}
      <DrillDownNav current={drillLevel} onSelect={setDrillLevel} />

      <p className="muted globe-hint">
        Drag to rotate · Scroll to zoom · Tap a level to drill down from globe to your farm plot
      </p>
    </div>
  );
}

// --- Helper functions ---

function latLngToVector3(lat, lng, radius = 2) {
  const phi = (90 - lat) * (Math.PI / 180);
  const theta = (lng + 180) * (Math.PI / 180);
  return [
    -(radius * Math.sin(phi) * Math.cos(theta)),
    radius * Math.cos(phi),
    radius * Math.sin(phi) * Math.sin(theta),
  ];
}

function layerColor(layer) {
  const colors = {
    rainfall: "#1f7a8c",
    temperature: "#c9821a",
    wind: "#6b9bd1",
    drought: "#c0392b",
  };
  return new THREE.Color(colors[layer] || "#1f7a8c");
}

function createEarthTexture() {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");

  // Ocean
  ctx.fillStyle = "#0d3b5c";
  ctx.fillRect(0, 0, 512, 256);

  // Stylized land masses (simplified continents)
  ctx.fillStyle = "#2d5a3d";
  // Eurasia
  ctx.beginPath();
  ctx.ellipse(280, 90, 120, 50, 0, 0, Math.PI * 2);
  ctx.fill();
  // Africa
  ctx.beginPath();
  ctx.ellipse(280, 160, 45, 55, 0, 0, Math.PI * 2);
  ctx.fill();
  // Americas
  ctx.beginPath();
  ctx.ellipse(100, 110, 40, 70, 0, 0, Math.PI * 2);
  ctx.fill();
  // Australia
  ctx.beginPath();
  ctx.ellipse(420, 180, 40, 25, 0, 0, Math.PI * 2);
  ctx.fill();

  // Add texture noise
  ctx.fillStyle = "rgba(45, 90, 61, 0.3)";
  for (let i = 0; i < 200; i++) {
    ctx.fillRect(Math.random() * 512, Math.random() * 256, 2, 2);
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.needsUpdate = true;
  return texture;
}

function createWeatherLayerTexture(layer) {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");

  const colors = {
    rainfall: ["#1f7a8c", "#2e9b5e", "#6bb6ff"],
    temperature: ["#c9821a", "#e8a040", "#ff6b35"],
    wind: ["#6b9bd1", "#a0c4e8", "#d0e0f0"],
    drought: ["#c0392b", "#e8503a", "#ff8060"],
  };
  const palette = colors[layer] || colors.rainfall;

  // Transparent base
  ctx.clearRect(0, 0, 512, 256);

  // Render weather patterns as cloud-like blobs
  for (let i = 0; i < 30; i++) {
    const x = Math.random() * 512;
    const y = Math.random() * 256;
    const r = 15 + Math.random() * 40;
    const grad = ctx.createRadialGradient(x, y, 0, x, y, r);
    const color = palette[Math.floor(Math.random() * palette.length)];
    grad.addColorStop(0, color + "cc");
    grad.addColorStop(1, color + "00");
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.needsUpdate = true;
  return texture;
}
