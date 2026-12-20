import { useState } from "react";
import { Clock, Copy, MapPin, Pencil, Phone, Plus, Send, Trash2, UserRound, UserRoundPlus } from "lucide-react";
import { copyText, telegramConnectUrl } from "../api.js";
import { formatClock, makeId, memberLabel, newReminder, normalizeReminders } from "../lib/family.js";
import RemindersEditor from "./RemindersEditor.jsx";
import { Card, EmptyState, Field, Modal, inputClass, primaryButtonClass } from "./ui.jsx";

function emptyMember() {
  return {
    name: "",
    call: "",
    city: "",
    phone: "",
    tg: "",
    reminders: [newReminder({ label: "Morning check-in", time: "08:00", days: "Every day" })],
    desc: "",
    parentAddon: "",
    childAddon: "",
  };
}

function MemberModal({ open, editing, onClose, onSave }) {
  const [form, setForm] = useState(emptyMember);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  // Reset the form whenever a different member opens the sheet.
  const [lastKey, setLastKey] = useState(null);
  const key = editing ? editing.id : open ? "new" : null;
  if (open && key !== lastKey) {
    setLastKey(key);
    setError("");
    setForm(
      editing
        ? {
            name: editing.name || "",
            call: editing.call || "",
            city: editing.city || "",
            phone: editing.phone || "",
            tg: editing.tg || "",
            reminders: normalizeReminders(editing),
            desc: editing.desc || "",
            parentAddon: editing.parentAddon || "",
            childAddon: editing.childAddon || "",
          }
        : emptyMember()
    );
  }
  if (!open && lastKey !== null) {
    // The next open should repopulate the form.
    setLastKey(null);
  }

  const patch = (field, value) => setForm((current) => ({ ...current, [field]: value }));

  const save = async () => {
    if (saving) return;
    if (!form.name.trim() || !form.call.trim()) {
      setError("Name and what to call them are required.");
      return;
    }
    if (!form.city.trim()) {
      setError("Add their current city or area so we can fetch their real-time weather.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      await onSave({
        ...(editing || {}),
        ...form,
        id: editing?.id || makeId("member"),
        name: form.name.trim(),
        call: form.call.trim(),
        city: form.city.trim(),
        primary: editing?.primary || false,
        role: editing?.role || "parent",
      });
    } catch (err) {
      setError(err?.message || "Could not save this member right now. Please try again.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      title={editing ? `Edit ${editing.call || editing.name}` : "Add family member"}
      onClose={onClose}
      footer={
        <button type="button" onClick={save} disabled={saving} className={`${primaryButtonClass} w-full disabled:opacity-60`}>
          {saving ? "Saving…" : editing ? "Update member" : "Save member"}
        </button>
      }
    >
      <div className="flex flex-col gap-md">
        {error ? (
          <div role="alert" className="rounded-control bg-red-container p-md font-label text-label-sm text-on-red-container">
            {error}
          </div>
        ) : null}

        <div className="grid grid-cols-2 gap-sm">
          <Field label="Name">
            <input
              className={inputClass}
              value={form.name}
              onChange={(event) => patch("name", event.target.value)}
              placeholder="Full name"
            />
          </Field>
          <Field label="What to call them">
            <input
              className={inputClass}
              value={form.call}
              onChange={(event) => patch("call", event.target.value)}
              placeholder="e.g., Papa"
            />
          </Field>
        </div>

        <Field
          label="Current city / area"
          hint="Used to fetch their real-time weather report and weather-aware outdoor reminders."
        >
          <input
            className={inputClass}
            value={form.city}
            onChange={(event) => patch("city", event.target.value)}
            placeholder="e.g., Belagavi, Karnataka"
            autoComplete="address-level2"
          />
        </Field>

        <div className="grid grid-cols-2 gap-sm">
          <Field label="Phone number">
            <input
              className={`${inputClass} tabular-nums`}
              type="tel"
              value={form.phone}
              onChange={(event) => patch("phone", event.target.value)}
              placeholder="+91 98..."
            />
          </Field>
          <Field label="Telegram user ID" hint="Numeric chat ID gets the greeting automatically. For @username, copy the parent invite after saving.">
            <input
              className={inputClass}
              value={form.tg}
              onChange={(event) => patch("tg", event.target.value)}
              placeholder="@username or numeric ID"
            />
          </Field>
        </div>

        <RemindersEditor
          reminders={form.reminders}
          onChange={(reminders) => patch("reminders", reminders)}
        />

        <Field label="What are they going through?">
          <textarea
            rows={2}
            className={inputClass}
            value={form.desc}
            onChange={(event) => patch("desc", event.target.value)}
            placeholder="Describe health context or daily routine..."
          />
        </Field>

        <div className="flex items-start gap-sm rounded-control border border-dashed border-outline bg-surface p-sm">
          <Send className="mt-0.5 h-[18px] w-[18px] shrink-0 text-primary" aria-hidden="true" />
          <p className="font-label text-label-sm text-muted">
            Telegram check-ins and weather-aware outdoor reminders are included for each member.
          </p>
        </div>

        <div className="grid grid-cols-2 gap-sm">
          <Field label="Parent’s add-on">
            <input
              className={inputClass}
              value={form.parentAddon}
              onChange={(event) => patch("parentAddon", event.target.value)}
              placeholder="Parent note"
            />
          </Field>
          <Field label="Your add-on">
            <input
              className={inputClass}
              value={form.childAddon}
              onChange={(event) => patch("childAddon", event.target.value)}
              placeholder="Child note"
            />
          </Field>
        </div>
      </div>
    </Modal>
  );
}

export default function MembersView({ members = [], onSave, onDelete, onToast }) {
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleteId, setDeleteId] = useState(null);

  const copyParentInvite = async (member) => {
    if (!member.invite_code) {
      onToast?.("This member has no Telegram invite code yet. Save them again after the backend update.");
      return;
    }
    try {
      await copyText(telegramConnectUrl(member.invite_code, "parent"));
      onToast?.(`Parent invite copied. Send it to ${member.call || member.name}; the bot will greet them when they open it.`);
    } catch {
      onToast?.("Could not copy the parent invite from this browser.");
    }
  };

  const openNew = () => {
    setEditing(null);
    setModalOpen(true);
  };

  const openEdit = (member) => {
    setEditing(member);
    setModalOpen(true);
  };

  const save = async (member) => {
    await onSave(member);
    setModalOpen(false);
    setEditing(null);
  };

  return (
    <div className="flex animate-fade-up flex-col gap-lg">
      <div className="flex items-center justify-between gap-sm">
        <div className="flex flex-col gap-xs">
          <h1 className="font-headline text-headline-lg text-on-surface">Family members</h1>
          <p className="font-body text-body-md text-muted">Manage schedules, details, and notes.</p>
        </div>
        <button
          type="button"
          onClick={openNew}
          className="inline-flex min-h-[44px] shrink-0 items-center justify-center gap-1.5 rounded-control bg-primary px-md py-2 font-label text-label-md text-on-primary transition-opacity hover:opacity-95"
        >
          <Plus className="h-[18px] w-[18px]" aria-hidden="true" />
          Add member
        </button>
      </div>

      {members.length === 0 ? (
        <EmptyState
          icon={UserRoundPlus}
          title="No family members yet"
          body="Add a parent to set up their first check-in schedule."
          action={
            <button type="button" onClick={openNew} className={primaryButtonClass}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add member
            </button>
          }
        />
      ) : (
        <div className="flex flex-col gap-md">
          {members.map((member) => {
            const deleting = deleteId === member.id;
            return (
              <Card key={member.id} className="flex flex-col gap-md">
                <div className="flex items-start justify-between gap-sm">
                  <div className="flex min-w-0 items-start gap-sm">
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary-container text-on-primary-container">
                      <UserRound className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <div className="flex min-w-0 flex-col">
                      <span className="truncate font-title text-title-md text-on-surface-card">
                        {memberLabel(member)}
                      </span>
                      <span className="font-label text-label-sm text-muted">
                        {normalizeReminders(member).length}{" "}
                        {normalizeReminders(member).length === 1 ? "reminder" : "reminders"} configured
                      </span>
                    </div>
                  </div>
                  <span
                    className={`shrink-0 rounded-full px-2.5 py-1 font-label text-label-sm ${
                      member.primary
                        ? "bg-primary-container text-on-primary-container"
                        : "bg-surface-subtle text-on-surface-subtle"
                    }`}
                  >
                    {member.primary ? "Primary" : "Upcoming"}
                  </span>
                </div>

                <div className="flex flex-col gap-xs rounded-control bg-surface p-sm">
                  {normalizeReminders(member).map((reminder) => (
                    <div key={reminder.id} className="flex items-start gap-sm">
                      <Clock className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                      <div className="flex min-w-0 flex-1 flex-col">
                        <span className="font-label text-label-md text-on-surface">
                          {reminder.label || "Daily check-in"}
                        </span>
                        <span className="font-label text-label-sm tabular-nums text-muted">
                          {formatClock(reminder.time)} · {reminder.days}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>

                {member.city ? (
                  <span className="inline-flex items-center gap-1.5 font-label text-label-md text-muted">
                    <MapPin className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                    {member.city}
                  </span>
                ) : null}

                {member.phone || member.tg ? (
                  <div className="grid grid-cols-1 gap-xs font-label text-label-md text-muted sm:grid-cols-2">
                    {member.phone ? (
                      <span className="inline-flex items-center gap-1.5 tabular-nums">
                        <Phone className="h-3.5 w-3.5" aria-hidden="true" />
                        {member.phone}
                      </span>
                    ) : null}
                    {member.tg ? (
                      <span className="inline-flex items-center gap-1.5">
                        <Send className="h-3.5 w-3.5" aria-hidden="true" />
                        {member.tg}
                      </span>
                    ) : null}
                  </div>
                ) : null}

                {member.desc ? <p className="font-body text-body-md text-on-surface-card">{member.desc}</p> : null}

                {member.invite_code ? (
                  <button
                    type="button"
                    onClick={() => copyParentInvite(member)}
                    className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control border border-outline bg-surface px-md py-2 font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle"
                  >
                    <Copy className="h-[18px] w-[18px]" aria-hidden="true" />
                    Copy parent Telegram invite
                  </button>
                ) : null}

                {member.parentAddon || member.childAddon ? (
                  <div className="flex flex-col gap-xs rounded-control bg-surface p-sm font-label text-label-sm text-muted">
                    {member.parentAddon ? <span>Parent add-on: {member.parentAddon}</span> : null}
                    {member.childAddon ? <span>Your add-on: {member.childAddon}</span> : null}
                  </div>
                ) : null}

                {deleting ? (
                  <div className="flex flex-col gap-sm rounded-control border border-red-container bg-red-container p-sm">
                    <p className="font-label text-label-sm text-on-red-container">
                      Remove {memberLabel(member)} from this family? Their schedule will stop in this preview.
                    </p>
                    <div className="grid grid-cols-2 gap-sm">
                      <button
                        type="button"
                        onClick={() => setDeleteId(null)}
                        className="min-h-[44px] rounded-control border border-outline bg-surface-card px-md font-label text-label-md text-on-surface"
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          const ok = await onDelete?.(member.id);
                          if (ok !== false) setDeleteId(null);
                        }}
                        className="min-h-[44px] rounded-control bg-red px-md font-label text-label-md text-on-red"
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="grid grid-cols-2 gap-sm border-t border-outline pt-md">
                    <button
                      type="button"
                      onClick={() => openEdit(member)}
                      className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-control border border-outline bg-surface font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle"
                    >
                      <Pencil className="h-[18px] w-[18px]" aria-hidden="true" />
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleteId(member.id)}
                      disabled={members.length === 1}
                      title={members.length === 1 ? "At least one member is needed" : undefined}
                      className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-control border border-outline bg-surface font-label text-label-md text-red transition-colors hover:bg-red-container disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      <Trash2 className="h-[18px] w-[18px]" aria-hidden="true" />
                      Delete
                    </button>
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      )}

      <MemberModal
        open={modalOpen}
        editing={editing}
        onClose={() => setModalOpen(false)}
        onSave={save}
      />
    </div>
  );
}
