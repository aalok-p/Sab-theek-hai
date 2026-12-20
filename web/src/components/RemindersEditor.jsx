import { Plus, Trash2 } from "lucide-react";
import { DAY_OPTIONS, newReminder, normalizeReminders } from "../lib/family.js";
import { Field, inputClass, secondaryButtonClass } from "./ui.jsx";

function nextTime(reminders) {
  const last = reminders[reminders.length - 1]?.time || "07:30";
  const [hour, minute] = last.split(":").map(Number);
  const nextHour = Number.isFinite(hour) ? Math.min(hour + 2, 23) : 9;
  return `${String(nextHour).padStart(2, "0")}:${String(Number.isFinite(minute) ? minute : 0).padStart(2, "0")}`;
}

export default function RemindersEditor({ reminders, onChange }) {
  const list = normalizeReminders(reminders);

  const update = (id, patch) => {
    onChange(list.map((reminder) => (reminder.id === id ? { ...reminder, ...patch } : reminder)));
  };

  const add = () => {
    onChange([
      ...list,
      newReminder({
        label: list.length === 0 ? "Morning check-in" : "",
        time: nextTime(list),
        days: list[0]?.days || "Every day",
      }),
    ]);
  };

  const remove = (id) => {
    if (list.length <= 1) return;
    onChange(list.filter((reminder) => reminder.id !== id));
  };

  return (
    <div className="flex flex-col gap-sm">
      <div className="flex items-center justify-between gap-sm">
        <div className="flex flex-col">
          <span className="font-label text-label-md text-on-surface">Reminders</span>
          <span className="font-label text-label-sm text-muted">Add as many reminders as you need.</span>
        </div>
        <span className="shrink-0 rounded-full bg-primary-container px-2.5 py-1 font-label text-label-sm text-on-primary-container">
          {list.length} {list.length === 1 ? "reminder" : "reminders"}
        </span>
      </div>

      <div className="flex flex-col gap-sm">
        {list.map((reminder, index) => (
          <div
            key={reminder.id}
            className="flex flex-col gap-sm rounded-control border border-outline bg-surface p-sm"
          >
            <div className="flex items-center justify-between gap-sm">
              <span className="font-label text-label-sm text-muted">Reminder {index + 1}</span>
              <button
                type="button"
                onClick={() => remove(reminder.id)}
                disabled={list.length <= 1}
                title={list.length <= 1 ? "At least one reminder is needed" : "Remove reminder"}
                className="inline-flex min-h-[36px] items-center gap-1 rounded-sm px-2 font-label text-label-sm text-muted transition-colors hover:text-red disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Trash2 className="h-4 w-4" aria-hidden="true" />
                Remove
              </button>
            </div>

            <Field label="Reminder name (optional)">
              <input
                className={inputClass}
                value={reminder.label}
                onChange={(event) => update(reminder.id, { label: event.target.value })}
                placeholder={index === 0 ? "e.g., Morning BP tablet" : "e.g., Evening walk reminder"}
              />
            </Field>

            <div className="grid grid-cols-2 gap-sm">
              <Field label="Time">
                <input
                  type="time"
                  className={`${inputClass} tabular-nums`}
                  value={reminder.time}
                  onChange={(event) => update(reminder.id, { time: event.target.value })}
                />
              </Field>
              <Field label="Days">
                <select
                  className={inputClass}
                  value={reminder.days}
                  onChange={(event) => update(reminder.id, { days: event.target.value })}
                >
                  {DAY_OPTIONS.map((day) => (
                    <option key={day}>{day}</option>
                  ))}
                </select>
              </Field>
            </div>
          </div>
        ))}
      </div>

      <button type="button" onClick={add} className={`${secondaryButtonClass} w-full`}>
        <Plus className="h-[18px] w-[18px]" aria-hidden="true" />
        Add another reminder
      </button>
    </div>
  );
}
