import { useEffect, useRef, useState } from 'react';
import { CheckCircle2, ExternalLink, GraduationCap, Info, KeyRound, LogOut, Mic, Palette, Settings as SettingsIcon, Target, User } from 'lucide-react';
import { PageHeader, Card, Button, Badge } from '@/components/ui';
import { ThemePicker } from '@/components/Brand';
import { useAuth, type ProfileChanges } from '@/context/AuthContext';
import { useAIStatus } from '@/hooks/useAIStatus';
import { ADMIN_URL } from '@/services/api';
import type { CefrLevel } from '@/types';

const LEVELS: CefrLevel[] = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];

export function SettingsPage() {
  const { user, updateProfile, logout } = useAuth();
  const status = useAIStatus();
  const [goal, setGoal] = useState(user?.dailyGoalMinutes ?? 20);
  const [saveState, setSaveState] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle');
  const savedTimer = useRef<number>();

  const save = async (changes: ProfileChanges) => {
    setSaveState('saving');
    try {
      await updateProfile(changes);
      setSaveState('saved');
      window.clearTimeout(savedTimer.current);
      savedTimer.current = window.setTimeout(() => setSaveState('idle'), 1500);
    } catch {
      setSaveState('error');
    }
  };

  // Persist the slider once the user stops dragging
  useEffect(() => {
    if (!user || goal === user.dailyGoalMinutes) return;
    const t = window.setTimeout(() => void save({ dailyGoalMinutes: goal }), 500);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [goal]);

  if (!user) return null;

  const accountType = user.isDemo ? 'Demo account' : user.isStaff ? 'Administrator' : 'Learner';

  return (
    <div>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <PageHeader title="Settings" subtitle="Manage your profile and preferences." icon={SettingsIcon} />
        <SaveIndicator state={saveState} demo={user.isDemo} />
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card>
          <div className="flex items-center gap-2">
            <User className="h-4 w-4 text-brand-600" />
            <h2 className="section-title">Profile</h2>
          </div>
          <div className="mt-4 space-y-3 text-sm">
            <Row label="Name" value={user.name} />
            {!user.isDemo && <Row label="Username" value={user.username} />}
            <Row label="Email" value={user.email} />
            <Row label="Account type" value={<Badge tone={user.isDemo ? 'warning' : 'brand'}>{accountType}</Badge>} />
            <Row label="Joined" value={user.joinedAt} />
          </div>
        </Card>

        <Card>
          <div className="flex items-center gap-2">
            <Palette className="h-4 w-4 text-brand-600" />
            <h2 className="section-title">Appearance</h2>
          </div>
          <p className="mt-2 text-sm text-navy-500">Choose light, dark, or follow your device setting.</p>
          <div className="mt-4">
            <ThemePicker />
          </div>
        </Card>

        <Card>
          <div className="flex items-center gap-2">
            <GraduationCap className="h-4 w-4 text-brand-600" />
            <h2 className="section-title">CEFR level</h2>
          </div>
          <p className="mt-2 text-sm text-navy-500">Set the level used to tailor AI conversations and feedback.</p>
          <div className="mt-4 grid grid-cols-3 gap-2 sm:grid-cols-6">
            {LEVELS.map((l) => (
              <button
                key={l}
                onClick={() => void save({ cefrLevel: l })}
                className={`rounded-xl border py-2.5 text-sm font-semibold transition ${
                  user.cefrLevel === l ? 'border-brand-500 bg-brand-50 text-brand-700' : 'border-navy-100 text-navy-600 hover:bg-navy-50'
                }`}
              >
                {l}
              </button>
            ))}
          </div>
        </Card>

        <Card>
          <div className="flex items-center gap-2">
            <Target className="h-4 w-4 text-brand-600" />
            <h2 className="section-title">Daily learning goal</h2>
          </div>
          <p className="mt-2 text-sm text-navy-500">Target minutes of practice per day.</p>
          <div className="mt-4 flex items-center gap-4">
            <input
              type="range"
              min={5}
              max={120}
              step={5}
              value={goal}
              onChange={(e) => setGoal(Number(e.target.value))}
              aria-label="Daily goal in minutes"
              className="flex-1 accent-brand-600"
            />
            <span className="w-20 text-right text-lg font-bold text-navy-800">{goal}m</span>
          </div>
        </Card>

        <Card>
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-brand-600" />
            <h2 className="section-title">AI service status</h2>
          </div>
          <div className="mt-3 space-y-2 text-sm">
            <Row label="Live AI configured" value={!status ? <Badge tone="neutral">Checking…</Badge> : status.configured ? <Badge tone="success">Yes</Badge> : <Badge tone="warning">No — demo fallback</Badge>} />
            <Row label="Provider" value={status?.provider ?? '—'} />
          </div>
          <div className="mt-4 rounded-xl bg-navy-50/60 p-3 text-xs text-navy-500">
            <Info className="mr-1 inline h-3.5 w-3.5" />
            To enable live AI, run the backend with <code className="rounded bg-surface px-1">GEMINI_API_KEY</code> set in <code className="rounded bg-surface px-1">backend/.env</code>. The key stays on the server and is never sent to the browser.
          </div>
        </Card>

        <Card>
          <div className="flex items-center gap-2">
            <Mic className="h-4 w-4 text-brand-600" />
            <h2 className="section-title">Microphone & browser notes</h2>
          </div>
          <ul className="mt-3 space-y-2 text-sm text-navy-600">
            <li>Speech recognition uses your browser's built-in API (best in Chrome over HTTPS).</li>
            <li>Allow microphone access when prompted. No audio is stored.</li>
            <li>If your browser doesn't support speech recognition, you can still type in the speaking tutor.</li>
          </ul>
        </Card>

        <Card className="lg:col-span-2">
          <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <h2 className="section-title">{user.isDemo ? 'End demo session' : 'Sign out'}</h2>
              <p className="mt-1 text-sm text-navy-500">
                {user.isDemo ? 'Exit the demo and return to the landing page.' : 'Sign out of SpeakUz AI on this device.'}
              </p>
            </div>
            <div className="flex gap-2">
              {user.isStaff && (
                <a href={ADMIN_URL} target="_blank" rel="noreferrer" className="btn-soft">
                  Admin panel <ExternalLink className="h-4 w-4" />
                </a>
              )}
              <Button onClick={() => void logout()} variant="ghost">
                <LogOut className="h-4 w-4" /> {user.isDemo ? 'Exit demo' : 'Sign out'}
              </Button>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}

function SaveIndicator({ state, demo }: { state: 'idle' | 'saving' | 'saved' | 'error'; demo: boolean }) {
  if (state === 'idle') return null;
  if (state === 'error') return <Badge tone="error">Could not save — try again</Badge>;
  if (state === 'saving') return <Badge tone="neutral">Saving…</Badge>;
  return (
    <Badge tone="success">
      <CheckCircle2 className="h-3.5 w-3.5" /> {demo ? 'Updated for this session' : 'Saved'}
    </Badge>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-navy-100 pb-2 last:border-0">
      <span className="text-navy-500">{label}</span>
      <span className="truncate font-medium text-navy-800">{value}</span>
    </div>
  );
}
