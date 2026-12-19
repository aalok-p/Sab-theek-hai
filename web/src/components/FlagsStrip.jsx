const FLAG_LINES = {
  red_chest_breath: "Chest pain or breathlessness mentioned",
  red_fall_hurt: "A fall, or a hard slip",
  red_speech_face: "Speech, face or confusion change mentioned",
  red_faint: "Fainting mentioned together with dizziness",
  red_co_risk: "Closed-room heating together with a symptom",
  backstop_red_words: "A red-flag word was heard",
  amber_co_env: "Heating in a closed room",
  amber_dizzy_2_of_7: "Dizziness on 2 or more days this week",
  amber_meds_2_of_7: "Medicine missed on 2 or more days this week",
  amber_dizzy_and_meds: "Dizziness and a missed medicine within 3 days — worth a call",
  amber_downplay_3: "Said he was fine while mentioning a change on 3 days",
  amber_mood_3: "Low or anxious mood for 3 days in a row",
  amber_activity: "Stopped a regular walk after a slip or fog",
};

const SEVERITY = { red: 0, amber: 1, green: 2 };

function collectFlags(days) {
  const seen = new Map();
  for (const day of days) {
    const level = day.level || "green";
    for (const ruleId of day.flags || []) {
      const existing = seen.get(ruleId);
      if (!existing || SEVERITY[level] < SEVERITY[existing.level]) {
        seen.set(ruleId, { ruleId, level, date: day.date });
      }
    }
  }
  return [...seen.values()].sort((a, b) => SEVERITY[a.level] - SEVERITY[b.level]);
}

export default function FlagsStrip({ days = [] }) {
  const flags = collectFlags(days);
  return (
    <section className="section" aria-labelledby="flags-title">
      <div className="section-head">
        <h2 id="flags-title">What stood out this week</h2>
      </div>
      <div className="card flags-card">
        {flags.length === 0 ? (
          <p className="muted">No flags fired this week.</p>
        ) : (
          <ul className="flags-list">
            {flags.map((flag) => (
              <li key={flag.ruleId} className={`flag-row flag-${flag.level}`}>
                <span className={`flag-dot dot-${flag.level}`} aria-hidden="true" />
                <span>{FLAG_LINES[flag.ruleId] || flag.ruleId}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
