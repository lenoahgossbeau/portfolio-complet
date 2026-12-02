'use client';
import { installAuthFetch } from '@/lib/authFetch';

// Installé une seule fois, avant tout rendu enfant : les enfants montent après ce module.
if (typeof window !== 'undefined') installAuthFetch();

export default function AuthFetchInit() {
  return null;
}
