"use client"

import { useState } from "react"
import Link from "next/link"
import { toast } from "sonner"
import { CalendarDays, Loader2, MapPin } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Textarea } from "@/components/ui/textarea"
import { colocationsService } from "@/services/colocations.service"
import { getErrorMessage } from "@/services/api-client"
import type { ColocationListing } from "@/types/colocation"

function formatDate(value?: string | null) {
  if (!value) return "Date flexible"
  return new Intl.DateTimeFormat("fr-TN", { dateStyle: "medium" }).format(new Date(value))
}

export function ListingRequestDialog({
  listing,
  isAuthenticated,
  onClose,
  onSubmitted,
}: {
  listing: ColocationListing | null
  isAuthenticated: boolean
  onClose: () => void
  onSubmitted: () => void
}) {
  const [roomId, setRoomId] = useState("")
  const [message, setMessage] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!listing) return
    setBusy(true)
    setError("")
    try {
      await colocationsService.requestListing(listing.id, message.trim(), roomId ? Number(roomId) : undefined)
      toast.success("Votre demande a été envoyée.")
      onSubmitted()
      onClose()
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open={Boolean(listing)} onOpenChange={(open) => { if (!open) onClose() }}>
      <DialogContent className="sm:max-w-xl">
        {listing && <>
          <DialogHeader>
            <DialogTitle>{listing.title}</DialogTitle>
            <DialogDescription>{listing.city}{listing.neighborhood ? ` · ${listing.neighborhood}` : ""} · proposé par {listing.ownerName}</DialogDescription>
          </DialogHeader>
          <div className="flex flex-col gap-3 text-sm">
            <p className="leading-6 text-muted-foreground">{listing.description}</p>
            <div className="flex flex-wrap gap-x-5 gap-y-2 text-muted-foreground"><span className="inline-flex items-center gap-2"><MapPin aria-hidden="true" className="size-4 text-primary" />{listing.availableRooms} chambre{listing.availableRooms === 1 ? "" : "s"} disponible{listing.availableRooms === 1 ? "" : "s"}</span><span className="inline-flex items-center gap-2"><CalendarDays aria-hidden="true" className="size-4 text-primary" />Entrée : {formatDate(listing.moveInDate)}</span><span className="font-semibold text-foreground">À partir de {listing.monthlyRent} TND / mois</span></div>
          </div>
          {isAuthenticated ? <form onSubmit={submit} className="flex flex-col gap-4">
            <FieldGroup>
              {listing.rooms.some((room) => room.isAvailable) && <Field><FieldLabel htmlFor="request-room">Chambre souhaitée</FieldLabel><select id="request-room" value={roomId} onChange={(event) => setRoomId(event.target.value)} className="h-10 rounded-md border border-input bg-background px-3 text-sm"><option value="">Je souhaite discuter de toutes les chambres</option>{listing.rooms.filter((room) => room.isAvailable).map((room) => <option key={room.id} value={room.id}>{room.title} — {room.monthlyRent} TND / mois</option>)}</select></Field>}
              <Field><FieldLabel htmlFor="request-message">Message au propriétaire</FieldLabel><Textarea id="request-message" value={message} onChange={(event) => setMessage(event.target.value)} required maxLength={2000} rows={4} placeholder="Présentez-vous et expliquez ce que vous recherchez." /></Field>
            </FieldGroup>
            {error && <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>}
            <DialogFooter><Button type="button" variant="outline" onClick={onClose}>Annuler</Button><Button type="submit" disabled={busy}>{busy && <Loader2 data-icon="inline-start" className="animate-spin" />}Envoyer ma demande</Button></DialogFooter>
          </form> : <div className="flex flex-col gap-3"><Alert><AlertDescription>Connectez-vous pour contacter le propriétaire et envoyer une demande.</AlertDescription></Alert><Button asChild><Link href="/connexion">Se connecter</Link></Button></div>}
        </>}
      </DialogContent>
    </Dialog>
  )
}
