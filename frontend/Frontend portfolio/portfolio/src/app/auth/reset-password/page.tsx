'use client';
import { Suspense, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { API_BASE_URL } from '@/lib/api';
import { useLanguage } from '@/hooks/useLanguage';
import { t } from '@/locales/translations';
import Navbar from '@/components/Navbar';

function ResetPasswordForm() {
  const { language } = useLanguage();
  const token = useSearchParams().get('token') || '';
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (password.length < 8) {
      setError(t('reset_password_too_short', language));
      return;
    }
    if (password !== confirm) {
      setError(t('passwords_not_match', language));
      return;
    }
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/auth/reset-password`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token, new_password: password }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(typeof data.detail === 'string' ? data.detail : t('reset_password_missing_token', language));
      }
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  if (!token) {
    return (
      <div className="rounded-md bg-red-50 p-4">
        <p className="text-sm text-red-700">{t('reset_password_missing_token', language)}</p>
      </div>
    );
  }

  if (done) {
    return (
      <div className="rounded-md bg-green-50 p-4">
        <p className="text-sm text-green-700">{t('reset_password_done', language)}</p>
      </div>
    );
  }

  const inputClass =
    'appearance-none block w-full px-3 py-2 border border-gray-300 placeholder-gray-500 text-gray-900 rounded-md focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm';

  return (
    <form className="space-y-6" onSubmit={handleSubmit}>
      {error && (
        <div className="rounded-md bg-red-50 p-4">
          <p className="text-sm text-red-700">{error}</p>
        </div>
      )}
      <input type="password" required autoComplete="new-password" className={inputClass}
        placeholder={t('new_password', language)} value={password} onChange={(e) => setPassword(e.target.value)} />
      <input type="password" required autoComplete="new-password" className={inputClass}
        placeholder={t('confirm_password', language)} value={confirm} onChange={(e) => setConfirm(e.target.value)} />
      <button
        type="submit"
        disabled={loading}
        className="w-full flex justify-center py-2 px-4 text-sm font-medium rounded-md text-white bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50"
      >
        {loading ? t('reset_password_saving', language) : t('reset_password_submit', language)}
      </button>
    </form>
  );
}

export default function ResetPasswordPage() {
  const { language } = useLanguage();
  return (
    <>
      <Navbar />
      <div className="min-h-screen flex items-center justify-center bg-gray-50 py-12 px-4 sm:px-6 lg:px-8">
        <div className="max-w-md w-full space-y-6">
          <h2 className="text-center text-3xl font-extrabold text-gray-900">
            {t('reset_password_title', language)}
          </h2>
          <Suspense fallback={null}>
            <ResetPasswordForm />
          </Suspense>
          <div className="text-center">
            <Link href="/auth/login" className="text-sm text-indigo-600 hover:text-indigo-500">
              {t('back_to_login', language)}
            </Link>
          </div>
        </div>
      </div>
    </>
  );
}
