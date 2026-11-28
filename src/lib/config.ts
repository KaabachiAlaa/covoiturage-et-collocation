export const APP_NAME = "Covoiturage et Colocation"

const configuredApiUrl = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/+$/, "")

// API endpoints in this app include their `/api` prefix, so keep API_URL at the backend origin.
export const API_URL = configuredApiUrl.replace(/\/api$/i, "")

export const isApiConfigured = API_URL.length > 0

export const PHONE_PREFIX = "+216"
