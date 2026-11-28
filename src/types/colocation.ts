export interface ColocationListing {
  id: number
  ownerId: string
  ownerName: string
  title: string
  description: string
  city: string
  neighborhood: string
  monthlyRent: string
  availableRooms: number
  moveInDate: string | null
  status: "draft" | "published" | "paused" | "closed"
  rooms: Array<{ id: number; title: string; description: string; monthlyRent: string; isAvailable: boolean }>
}

export interface RoommateProfile {
  userId: string
  fullName: string
  city: string
  minMonthlyBudget: string
  maxMonthlyBudget: string
  moveInDate: string | null
  bio: string
  lifestylePreferences: Record<string, unknown>
  discoverable: boolean
}

export interface ColocationRequest {
  id: number
  applicantId?: string
  applicantName?: string
  listing?: ColocationListing
  recipientId?: string
  recipientName?: string
  senderId?: string
  senderName?: string
  room?: { id: number; title: string; monthlyRent: string } | null
  message: string
  status: "pending" | "accepted" | "rejected" | "withdrawn"
  createdAt?: string
  direction?: "sent" | "received"
}
