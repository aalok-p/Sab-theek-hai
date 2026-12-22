import { Link } from 'react-router-dom';
import { Page } from '../ui';

export function PrivacyPage() {
  return (
    <Page narrow>
      <div className="stack">
        <div className="row">
          <Link className="btn btn-secondary btn-small" to="/">Back</Link>
        </div>
        <p className="eyebrow">Hushiee</p>
        <h1 className="title">Privacy Policy</h1>
        <p className="muted">Last updated: December 22, 2026</p>

        <div className="card stack">
          <p className="subtitle">
            Hushiee is a family communication tool that helps families stay connected with elderly parents.
            It is not a medical device and does not provide medical advice.
          </p>

          <h2 className="label">Information we collect</h2>
          <p className="muted">
            When you use Hushiee, we may collect account information you provide (such as name, email,
            and Google sign-in details), family and parent profile details you add (such as display name,
            city, language, reminders, and health conditions you choose to share), messages and voice notes
            sent through the app, and basic technical data needed to run the service.
          </p>

          <h2 className="label">How we use information</h2>
          <p className="muted">
            We use this information to provide the check-in service, transcribe voice notes, generate family
            updates and reminders, show weather context, and keep the app working safely. We use the
            information only to operate Hushiee for you and your family.
          </p>

          <h2 className="label">Voice and messages</h2>
          <p className="muted">
            Voice notes are processed to provide the service. Transcripts and raw audio are not intended to
            be shown to family members; families see short summaries. Please avoid sharing sensitive
            information you do not want processed by the service.
          </p>

          <h2 className="label">Sharing</h2>
          <p className="muted">
            We do not sell your personal information. Information is shared only with service providers
            needed to run Hushiee (such as hosting, authentication, speech-to-text, and AI processing),
            or when required by law.
          </p>

          <h2 className="label">Data security</h2>
          <p className="muted">
            We take reasonable steps to protect your information, but no system is completely secure.
          </p>

          <h2 className="label">Your choices</h2>
          <p className="muted">
            You can stop using the service at any time. For questions or data requests, contact us at
            alokpal2803@gmail.com.
          </p>

          <h2 className="label">Contact</h2>
          <p className="muted">
            For privacy questions, contact: alokpal2803@gmail.com
          </p>
        </div>
      </div>
    </Page>
  );
}
