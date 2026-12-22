import { useEffect, useState, type FormEvent } from 'react';
import QRCode from 'qrcode';
import { post, type Me } from '../api';
import { useAuth } from '../auth';
import { Alert, Field, errorText } from '../ui';

type Step = 'password' | 'setup' | 'verify';

export default function Login() {
  const { setMe } = useAuth();
  const [step, setStep] = useState<Step>('password');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  const [setup, setSetup] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [qr, setQr] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (step !== 'setup' || setup) return;
    post<{ secret: string; otpauth_uri: string }>('/api/auth/totp/setup')
      .then(async (s) => {
        setSetup(s);
        setQr(await QRCode.toDataURL(s.otpauth_uri, { margin: 1, width: 200, color: { dark: '#0b0d10', light: '#edebe6' } }));
      })
      .catch((e) => setError(errorText(e)));
  }, [step, setup]);

  async function submitPassword(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const r = await post<{ mfa: 'setup' | 'verify' | 'none'; user: Me | null }>('/api/auth/login', { email, password });
      setPassword('');
      if (r.mfa === 'none' && r.user) setMe(r.user); // two-factor switched off on the server
      else if (r.mfa !== 'none') setStep(r.mfa);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function submitCode(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      setMe(await post<Me>('/api/auth/totp/verify', { code }));
    } catch (err) {
      setError(errorText(err));
      setCode('');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <div className="login__box">
        <p className="eyebrow">YEGHNIK · Admin</p>
        <h1>
          {step === 'password' ? (
            <>
              Sign <em>in</em>
            </>
          ) : step === 'setup' ? (
            <>
              Set up <em>two-factor</em>
            </>
          ) : (
            <>
              Enter your <em>code</em>
            </>
          )}
        </h1>
        <Alert>{error}</Alert>

        {step === 'password' && (
          <form onSubmit={submitPassword} className="stack">
            <Field label="Email">
              <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} autoFocus />
            </Field>
            <Field label="Password">
              <input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
            </Field>
            <button className="btn btn--gold" disabled={busy}>
              Continue
            </button>
          </form>
        )}

        {step !== 'password' && (
          <form onSubmit={submitCode} className="stack">
            {step === 'setup' && (
              <div className="totp-setup">
                <p className="muted">Scan with an authenticator app (1Password, Google Authenticator, Authy), then enter the 6-digit code.</p>
                {qr && <img src={qr} width={200} height={200} alt="QR code for your authenticator app" />}
                {setup && (
                  <p className="mono small">
                    Or type this key: <span className="select-all">{setup.secret.replace(/(.{4})/g, '$1 ').trim()}</span>
                  </p>
                )}
              </div>
            )}
            <Field label="6-digit code">
              <input
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="[0-9 ]{6,7}"
                required
                value={code}
                onChange={(e) => setCode(e.target.value)}
                autoFocus
              />
            </Field>
            <button className="btn btn--gold" disabled={busy}>
              Verify
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
