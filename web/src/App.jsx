import { useEffect, useState } from "react";
import { fetchDashboard } from "./api.js";
import Header from "./components/Header.jsx";
import Timeline from "./components/Timeline.jsx";
import FlagsStrip from "./components/FlagsStrip.jsx";
import AlertsList from "./components/AlertsList.jsx";
import Footer from "./components/Footer.jsx";

export default function App() {
  const params = new URLSearchParams(window.location.search);
  const family = params.get("family");
  const token = params.get("k");

  const [state, setState] = useState({ status: "loading" });

  useEffect(() => {
    let alive = true;
    fetchDashboard(family, token)
      .then(({ data, source }) => {
        if (alive) setState({ status: "ready", data, source });
      })
      .catch((error) => {
        if (alive) setState({ status: "error", message: error.message });
      });
    return () => {
      alive = false;
    };
  }, [family, token]);

  if (state.status === "loading") {
    return (
      <div className="page">
        <div className="card loading-card">Loading Papa's week…</div>
      </div>
    );
  }

  if (state.status === "error") {
    return (
      <div className="page">
        <div className="card error-card">
          <h1>Link not working</h1>
          <p>{state.message}</p>
        </div>
      </div>
    );
  }

  const { data, source } = state;
  const days = data.days || [];
  const today = data.today || {};
  const todayWeather = (days[0] && days[0].weather) || {};

  return (
    <div className="page">
      <Header parent={data.parent || {}} today={today} weather={todayWeather} />

      {source === "mock" && (
        <p className="notice">
          Mock data for UI preview. Earlier days are seeded for illustration.
        </p>
      )}
      {source === "live" && Number(data.seeded_days) > 0 && (
        <p className="notice">
          Earlier days are seeded for illustration; today's check-in is live.
        </p>
      )}

      <main className="stack">
        <Timeline days={days} />
        <FlagsStrip days={days} />
        <AlertsList alerts={data.alerts || []} />
      </main>

      <Footer />
    </div>
  );
}
