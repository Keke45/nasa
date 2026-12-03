import { useEffect, useState } from "react";
import {
  checkServerHealth,
  clearSession,
  getAstronautDirectory,
  getSession,
} from "./services/api";
import AstronautRegistration from "./admin/components/AstronautRegistration";
import AstronautRecords from "./admin/components/AstronautRecords";
import MissionControl from "./admin/components/MissionControl";
import PersonnelDashboard from "./admin/components/PersonnelDashboard";
import CrewHealthMonitoring from "./admin/components/CrewHealthMonitoring";
import TelemetrySubmission from "./admin/components/TelemetrySubmission";
import LoginScreen from "./components/LoginScreen";
import AstronautPortal from "./components/portal/AstronautPortal";
import "./App.css";
import "./portal.css";

const NAV_SECTIONS = [
  {
    heading: "PERSONNEL MANAGEMENT",
    items: [
      { id: "dashboard", icon: "▦", label: "Dashboard" },
      { id: "register", icon: "＋", label: "Register Astronaut" },
      { id: "records", icon: "▤", label: "Astronaut Records" },
    ],
  },
  {
    heading: "HEALTH MANAGEMENT",
    items: [
      { id: "health", icon: "♡", label: "Crew Health Monitoring" },
      { id: "mission", icon: "◎", label: "Mission Control" },
      { id: "submit", icon: "↤", label: "Submit Telemetry" },
    ],
  },
];

function AdminDashboard({ session, onOpenPortal, onLogout }) {
  const [health, setHealth] = useState(null);
  const [activePage, setActivePage] = useState("dashboard");
  const [directory, setDirectory] = useState([]);
  const [portalTarget, setPortalTarget] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadHealth() {
      try {
        const data = await checkServerHealth();
        if (!cancelled) {
          setHealth(data);
        }
      } catch {
        if (!cancelled) {
          setHealth(null);
        }
      }
    }

    loadHealth();

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;

    getAstronautDirectory()
      .then((entries) => {
        if (!cancelled) {
          setDirectory(entries);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setDirectory([]);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const effectivePortalTarget =
    portalTarget ||
    directory[0]?.astronaut_id ||
    directory[0]?.id ||
    "";

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <div className="brand-icon">A</div>

          <div>
            <h2>ASTRA</h2>
            <span>MISSION SYSTEM</span>
          </div>
        </div>

        {NAV_SECTIONS.map((section) => (
          <div className="sidebar-section" key={section.heading}>
            <p className="sidebar-heading">{section.heading}</p>

            {section.items.map((item) => (
              <button
                key={item.id}
                className={`sidebar-link ${
                  activePage === item.id ? "active" : ""
                }`}
                onClick={() => setActivePage(item.id)}
              >
                <span className="nav-icon">{item.icon}</span>
                <span>{item.label}</span>
              </button>
            ))}
          </div>
        ))}

        <div className="sidebar-section">
          <p className="sidebar-heading">CREW AREA</p>

          <select
            className="sidebar-select"
            value={effectivePortalTarget}
            onChange={(event) => setPortalTarget(event.target.value)}
            aria-label="Select astronaut portal"
          >
            {directory.length === 0 && (
              <option value="">No astronauts registered</option>
            )}
            {directory.map((entry) => {
              const id = entry.astronaut_id ?? entry.id;
              return (
                <option key={id} value={id}>
                  {entry.full_name ?? entry.name ?? id}
                </option>
              );
            })}
          </select>

          <button
            className="sidebar-link"
            onClick={() =>
              effectivePortalTarget &&
              onOpenPortal(effectivePortalTarget)
            }
            disabled={!effectivePortalTarget}
          >
            <span className="nav-icon">↗</span>
            <span>Open Astronaut Portal</span>
          </button>
        </div>

        <div className="sidebar-section">
          <p className="sidebar-heading">ACCOUNT</p>

          <div className="sidebar-user">
            <strong>{session.user?.username}</strong>
            <span>{session.user?.role}</span>
          </div>

          <button className="sidebar-link" onClick={onLogout}>
            <span className="nav-icon">⎋</span>
            <span>Sign out</span>
          </button>
        </div>

        <div className="sidebar-footer">
          <div
            className={`connection-indicator ${
              health ? "connected" : "disconnected"
            }`}
          ></div>

          <div>
            <strong>System Status</strong>
            <span>
              {health ? "Server Connected" : "Connection Unavailable"}
            </span>
          </div>
        </div>
      </aside>

      <main className="main-content">
        {activePage === "dashboard" && (
          <PersonnelDashboard
            onViewRecords={() => setActivePage("records")}
          />
        )}
        {activePage === "register" && <AstronautRegistration />}
        {activePage === "records" && <AstronautRecords />}
        {activePage === "health" && <CrewHealthMonitoring />}
        {activePage === "mission" && <MissionControl />}
        {activePage === "submit" && <TelemetrySubmission />}
      </main>
    </div>
  );
}

function App() {
  const [session, setSession] = useState(getSession);
  const [portalTarget, setPortalTarget] = useState(null);

  function handleLogout() {
    clearSession();
    setSession(null);
    setPortalTarget(null);
  }

  if (!session) {
    return <LoginScreen onLogin={setSession} />;
  }

  if (session.user?.role === "ASTRONAUT") {
    return (
      <div className="portal-view">
        <button
          className="portal-exit"
          type="button"
          onClick={handleLogout}
        >
          Sign out
        </button>
        <AstronautPortal astronautId={session.user.astronaut_id} />
      </div>
    );
  }

  if (portalTarget) {
    return (
      <div className="portal-view">
        <button
          className="portal-exit"
          type="button"
          onClick={() => setPortalTarget(null)}
        >
          ← Admin dashboard
        </button>
        <AstronautPortal astronautId={portalTarget} />
      </div>
    );
  }

  return (
    <AdminDashboard
      session={session}
      onOpenPortal={setPortalTarget}
      onLogout={handleLogout}
    />
  );
}

export default App;
