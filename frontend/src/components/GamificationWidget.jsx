import { useEffect, useState } from "react";
import { getGamificationStats } from "../api/endpoints";

/**
 * Gamification Widget (Part O.5) — streaks and badges.
 *
 * Deliberately lightweight, never punitive, never a gate. Shows the farmer's
 * current scan-upload and task-completion streaks, plus earned badges.
 * Softens the Missed Photo problem by rewarding consistency.
 */
export default function GamificationWidget() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    getGamificationStats()
      .then(setStats)
      .catch(() => setError(true));
  }, []);

  if (error || !stats) return null;

  const scanStreak = stats.streaks?.scan_upload;
  const taskStreak = stats.streaks?.task_completion;
  const badges = stats.badges || [];

  const hasContent =
    (scanStreak && scanStreak.current_count > 0) ||
    (taskStreak && taskStreak.current_count > 0) ||
    badges.length > 0;

  if (!hasContent) {
    return (
      <div className="panel gamification-widget">
        <h3>🏆 Your Progress</h3>
        <p className="muted" style={{ fontSize: 13 }}>
          Scan crops and complete tasks to build streaks and earn badges.
          Start with your first scan!
        </p>
      </div>
    );
  }

  return (
    <div className="panel gamification-widget">
      <h3>🏆 Your Progress</h3>
      <div className="streak-row">
        <StreakCard
          icon="📸"
          label="Scan Streak"
          count={scanStreak?.current_count || 0}
          best={scanStreak?.longest_count || 0}
        />
        <StreakCard
          icon="✅"
          label="Task Streak"
          count={taskStreak?.current_count || 0}
          best={taskStreak?.longest_count || 0}
        />
      </div>
      {badges.length > 0 && (
        <div className="badge-row">
          <span className="muted" style={{ fontSize: 12 }}>Badges earned:</span>
          <div className="badge-list">
            {badges.map((b) => (
              <span key={b.badge_type} className="badge-chip" title={b.label}>
                {badgeIcon(b.badge_type)} {b.label}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function StreakCard({ icon, label, count, best }) {
  const active = count > 0;
  return (
    <div className={`streak-card ${active ? "active" : ""}`}>
      <span className="streak-icon">{icon}</span>
      <div className="streak-count">
        {count > 0 ? `🔥 ${count}` : "0"}
        <span className="streak-unit"> days</span>
      </div>
      <span className="streak-label">{label}</span>
      {best > 0 && <span className="streak-best">Best: {best}</span>}
    </div>
  );
}

function badgeIcon(type) {
  const icons = {
    first_scan: "🌟",
    streak_7_scan: "🔥",
    streak_30_scan: "⚡",
    streak_7_task: "✅",
    streak_30_task: "🏅",
    health_improver: "📈",
    ten_tasks: "🎯",
    fifty_scans: "📸",
  };
  return icons[type] || "🏆";
}
