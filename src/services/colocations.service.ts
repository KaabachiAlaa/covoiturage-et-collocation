import type { Paginated } from "@/types/api"
import type { ColocationListing, ColocationRequest, RoommateProfile } from "@/types/colocation"
import { apiRequest } from "./api-client"

const BASE = "/api/colocations"

export const colocationsService = {
  listings: (query: { city?: string; minRent?: number; maxRent?: number; mine?: boolean; page?: number; pageSize?: number } = {}) =>
    apiRequest<Paginated<ColocationListing>>(`${BASE}/listings`, { query }),

  updateListing: (listingId: number, payload: {
    title?: string
    description?: string
    city?: string
    neighborhood?: string
    monthlyRent?: number
    availableRooms?: number
    moveInDate?: string | null
    status?: ColocationListing["status"]
  }) =>
    apiRequest<ColocationListing>(`${BASE}/listings/${listingId}`, { method: "PATCH", body: payload }),

  closeListing: (listingId: number) =>
    apiRequest<{ id: number; status: string }>(`${BASE}/listings/${listingId}`, { method: "DELETE" }),

  createListing: (payload: {
    title: string
    description: string
    city: string
    neighborhood?: string
    monthlyRent: number
    availableRooms: number
    moveInDate?: string
    rooms?: Array<{ title: string; description?: string; monthlyRent: number }>
  }) => apiRequest<ColocationListing>(`${BASE}/listings`, { method: "POST", body: payload }),

  createRoom: (listingId: number, payload: { title: string; description?: string; monthlyRent: number }) =>
    apiRequest(`${BASE}/listings/${listingId}/rooms`, { method: "POST", body: payload }),

  updateRoom: (listingId: number, roomId: number, payload: { title?: string; description?: string; monthlyRent?: number; isAvailable?: boolean }) =>
    apiRequest(`${BASE}/listings/${listingId}/rooms/${roomId}`, { method: "PATCH", body: payload }),

  removeRoom: (listingId: number, roomId: number) =>
    apiRequest(`${BASE}/listings/${listingId}/rooms/${roomId}`, { method: "DELETE" }),

  requestListing: (listingId: number, message: string, roomId?: number) =>
    apiRequest<{ id: number; status: string }>(`${BASE}/requests`, { method: "POST", body: { listingId, roomId, message } }),

  listingRequests: (direction: "sent" | "received") =>
    apiRequest<ColocationRequest[]>(`${BASE}/requests`, { query: { direction } }),

  decideListingRequest: (requestId: number, decision: "accept" | "reject" | "withdraw") =>
    apiRequest(`${BASE}/requests/${requestId}/${decision}`, { method: "POST" }),

  roommateProfile: () => apiRequest<RoommateProfile | null>(`${BASE}/me/preferences`),

  saveRoommateProfile: (payload: {
    city: string
    minMonthlyBudget: number
    maxMonthlyBudget: number
    moveInDate?: string
    bio?: string
    discoverable: boolean
    lifestylePreferences?: Record<string, unknown>
  }) => apiRequest<RoommateProfile>(`${BASE}/me/preferences`, { method: "PUT", body: payload }),

  roommates: (city?: string) => apiRequest<Paginated<RoommateProfile>>(`${BASE}/roommates`, { query: { city } }),

  roommateRequests: () => apiRequest<ColocationRequest[]>(`${BASE}/roommate-requests`),

  sendRoommateRequest: (recipientId: string, message: string) =>
    apiRequest<{ id: number; status: string }>(`${BASE}/roommate-requests`, { method: "POST", body: { recipientId, message } }),

  decideRoommateRequest: (requestId: number, decision: "accept" | "reject" | "withdraw") =>
    apiRequest(`${BASE}/roommate-requests/${requestId}/${decision}`, { method: "POST" }),
}
