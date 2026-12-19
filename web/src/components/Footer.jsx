export default function Footer() {
  const botUrl = import.meta.env.VITE_BOT_URL || "https://t.me/SabTheekHaiBot";
  return (
    <footer className="footer">
      <p>This tool never diagnoses or gives medical advice.</p>
      <p>
        <a href={botUrl} rel="noreferrer">
          Pause the check-ins
        </a>{" "}
        by sending <code>/band</code> to the bot.
      </p>
    </footer>
  );
}
