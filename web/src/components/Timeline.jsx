import DayCard from "./DayCard.jsx";

export default function Timeline({ days = [] }) {
  // The API returns newest first; the page reads oldest to newest.
  const ordered = [...days].reverse();
  const todayDate = days[0] && days[0].date;

  return (
    <section className="section" aria-labelledby="timeline-title">
      <div className="section-head">
        <h2 id="timeline-title">Last 7 days</h2>
        <span className="muted small">oldest → newest</span>
      </div>
      {ordered.length === 0 ? (
        <div className="card">No check-ins yet.</div>
      ) : (
        <div className="timeline" role="list">
          {ordered.map((day, index) => (
            <div role="listitem" key={day.date}>
              <DayCard
                day={day}
                isToday={day.date === todayDate}
                isLast={index === ordered.length - 1}
              />
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
