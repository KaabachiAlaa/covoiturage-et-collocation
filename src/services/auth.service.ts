import type { LoginRequest, RegisterRequest, Tokens } from "@/types/auth"
import { apiRequest } from "./api-client"
import { tokenStore } from "./token-store"

const BASE = "/api/Auth"

function storeTokens(tokens?: Tokens | null) {
  if (tokens?.refreshToken) tokenStore.setRefreshToken(tokens.refreshToken)
  if (tokens?.accessToken) tokenStore.setAccessToken(tokens.accessToken)
}

export const authService = {
  /** Creates the account and signs in immediately; the MVP does not require SMS verification. */
  async register(payload: RegisterRequest) {
    const tokens = await apiRequest<Tokens>(`${BASE}/register`, { method: "POST", body: payload, auth: false })
    storeTokens(tokens)
    return tokens
  },

  /** Login with phone number and password. */
  async login(payload: LoginRequest) {
    const tokens = await apiRequest<Tokens>(`${BASE}/login`, { method: "POST", body: payload, auth: false })
    storeTokens(tokens)
    return tokens
  },

  changePassword: (oldPassword: string, newPassword: string) =>
    apiRequest(`${BASE}/password/change`, { method: "POST", body: { oldPassword, newPassword } }),

  async logout() {
    try {
      await apiRequest(`${BASE}/logout/all`, { method: "POST" })
    } finally {
      tokenStore.clear()
    }
  },
}
