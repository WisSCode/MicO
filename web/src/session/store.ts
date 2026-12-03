import { create } from 'zustand'
import type { Me } from '@/api/generated/model'

export type SessionStatus = 'loading' | 'anonymous' | 'authenticated'

interface SessionState {
  status: SessionStatus
  /** Solo en memoria: nunca se guarda en localStorage ni en cookies accesibles. */
  accessToken: string | null
  user: Me | null
  /** Cambia al iniciar o cerrar sesión; descarta respuestas de una sesión anterior. */
  epoch: number
  signIn: (accessToken: string, user: Me) => void
  signOut: () => void
}

export const useSessionStore = create<SessionState>()((set) => ({
  status: 'loading',
  accessToken: null,
  user: null,
  epoch: 0,
  signIn: (accessToken, user) => {
    set((state) => ({ status: 'authenticated', accessToken, user, epoch: state.epoch + 1 }))
  },
  signOut: () => {
    set((state) => ({
      status: 'anonymous',
      accessToken: null,
      user: null,
      epoch: state.epoch + 1,
    }))
  },
}))
