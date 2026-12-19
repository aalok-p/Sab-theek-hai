const SYMPTOM_LABELS = {
  dizziness: "Dizzy",
  chest_pain: "Chest pain",
  breathless: "Breathless",
  fall: "Fall",
  slip: "Slip",
  headache: "Headache",
  joint_pain: "Joint pain",
  weakness: "Weak",
  cough_cold: "Cough/cold",
  poor_sleep: "Poor sleep",
  poor_appetite: "Appetite",
  confusion: "Confusion",
  speech_or_face: "Speech/face",
  other: "Other",
};

const MOOD_ICONS = {
  good: { icon: "🙂", label: "Mood good" },
  neutral: { icon: "😐", label: "Mood neutral" },
  low: { icon: "😔", label: "Mood low" },
  anxious: { icon: "😟", label: "Mood anxious" },
  irritable: { icon: "😠", label: "Mood irritable" },
  not_clear: { icon: "·", label: "Mood not clear" },
};

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

function dateParts(iso) {
  const date = new Date(`${iso}T12:00:00`);
  if (Number.isNaN(date.getTime())) return { weekday: "", day: "", month: "" };
  return {
    weekday: WEEKDAYS[date.getDay()],
    day: date.getDate(),
    month: date.toLocaleString("en-US", { month: "short" }),
  };
}

export default function DayCard({ day, isToday = false, isLast = false }) {
  const { weekday, day: dayNum } = dateParts(day.date);
  const level = ["green", "amber", "red"].includes(day.level) ? day.level : "green";
  const mood = MOOD_ICONS[day.mood] || MOOD_ICONS.not_clear;
  const temp = day.weather && day.weather.temp_c;
  const cold = temp !== null && temp !== undefined && Number(temp) < 12;
  const missedMeds = day.meds_taken === "no" || day.meds_taken === "partial";
  const symptoms = day.symptoms || [];

  return (
    <article className={`day-card day-edge-${level} ${isToday ? "day-today" : ""}`}>
      <div className="day-head">
        <span className="day-weekday">{weekday}</span>
        <span className="day-number">{dayNum}</span>
        {isToday && <span className="today-tag">Today</span>}
      </div>

      <div className="day-icons">
        <span className="mood-icon" title={mood.label} aria-label={mood.label}>
          {mood.icon}
        </span>
        {day.meds_taken === "yes" && (
          <span className="med-icon" title="Medicine taken" aria-label="Medicine taken">
            💊
          </span>
        )}
        {missedMeds && (
          <span
            className="med-icon med-missed"
            title={day.meds_taken === "partial" ? "Medicine partly taken" : "Medicine missed"}
            aria-label={day.meds_taken === "partial" ? "Medicine partly taken" : "Medicine missed"}
          >
            💊
          </span>
        )}
        {cold && (
          <span className="cold-icon" title={`Cold: ${Math.round(temp)}°C`} aria-label="Cold day">
            ❄
          </span>
        )}
      </div>

      <div className="chips">
        {symptoms.length === 0 && <span className="chip chip-none">No symptoms</span>}
        {symptoms.map((symptom, index) => (
          <span
            key={`${symptom.kind}-${index}`}
            className={`chip ${symptom.stated_directly ? "" : "chip-hollow"}`}
            title={symptom.stated_directly ? "Stated directly" : "Hinted, not stated directly"}
          >
            {SYMPTOM_LABELS[symptom.kind] || symptom.kind}
          </span>
        ))}
      </div>

      <div className="day-foot">
        {day.seeded && <span className="seeded-tag">seeded</span>}
        {!isLast && day.summary ? <span className="day-summary">{day.summary}</span> : null}
      </div>
    </article>
  );
}
