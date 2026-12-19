import StatusPill from "./StatusPill.jsx";

function weatherLine(parent, weather) {
  const bits = [];
  if (parent.city) bits.push(parent.city);
  if (weather && weather.temp_c !== undefined && weather.temp_c !== null) {
    bits.push(`${Math.round(weather.temp_c)}°C`);
  }
  if (weather && weather.summary) bits.push(weather.summary);
  return bits.join(" · ");
}

export default function Header({ parent, today, weather }) {
  const meta = weatherLine(parent, weather);
  return (
    <header className="header">
      <div className="header-top">
        <div>
          <p className="eyebrow">Sab Theek Hai</p>
          <h1>{parent.name || "Papa"}</h1>
          {meta && <p className="muted">{meta}</p>}
        </div>
        <StatusPill level={today.level} large />
      </div>
      <p className="today-line">{today.summary || "Today's check-in has not arrived yet."}</p>
    </header>
  );
}
