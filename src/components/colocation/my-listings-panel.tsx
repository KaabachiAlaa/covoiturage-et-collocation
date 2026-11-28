"use client"

import { useState } from "react"
import { toast } from "sonner"
import { BedDouble, Loader2, Pencil, Plus, Power, Trash2 } from "lucide-react"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { colocationsService } from "@/services/colocations.service"
import { getErrorMessage } from "@/services/api-client"
import type { ColocationListing } from "@/types/colocation"

function ListingManagerCard({ listing, onChanged }: { listing: ColocationListing; onChanged: () => void }) {
  const [editing, setEditing] = useState(false)
  const [addingRoom, setAddingRoom] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function updateListing(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError("")
    try {
      await colocationsService.updateListing(listing.id, {
        title: String(data.get("title")),
        city: String(data.get("city")),
        neighborhood: String(data.get("neighborhood") ?? ""),
        description: String(data.get("description")),
        monthlyRent: Number(data.get("monthlyRent")),
        availableRooms: Number(data.get("availableRooms")),
        moveInDate: String(data.get("moveInDate") ?? "") || undefined,
      })
      toast.success("Votre annonce a été mise à jour.")
      setEditing(false)
      onChanged()
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  async function addRoom(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError("")
    try {
      await colocationsService.createRoom(listing.id, {
        title: String(data.get("title")),
        description: String(data.get("description") ?? ""),
        monthlyRent: Number(data.get("monthlyRent")),
      })
      toast.success("La chambre a été ajoutée.")
      setAddingRoom(false)
      onChanged()
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  async function setRoomAvailability(roomId: number, isAvailable: boolean) {
    setBusy(true)
    setError("")
    try {
      await colocationsService.updateRoom(listing.id, roomId, { isAvailable })
      onChanged()
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  async function changeStatus() {
    setBusy(true)
    setError("")
    try {
      const status = listing.status === "published" ? "paused" : "published"
      await colocationsService.updateListing(listing.id, { status })
      toast.success(status === "published" ? "Annonce publiée." : "Annonce mise en pause.")
      onChanged()
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  async function closeListing() {
    setBusy(true)
    setError("")
    try {
      await colocationsService.closeListing(listing.id)
      toast.success("Annonce clôturée.")
      onChanged()
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div><CardTitle>{listing.title}</CardTitle><CardDescription className="mt-1">{listing.city}{listing.neighborhood ? ` · ${listing.neighborhood}` : ""} · {listing.monthlyRent} TND / mois</CardDescription></div>
          <Badge variant={listing.status === "published" ? "default" : "secondary"}>{listing.status}</Badge>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <p className="text-sm leading-6 text-muted-foreground">{listing.description}</p>
        <div className="flex items-center gap-2 text-sm text-muted-foreground"><BedDouble className="size-4" />{listing.availableRooms} chambre{listing.availableRooms === 1 ? "" : "s"} disponible{listing.availableRooms === 1 ? "" : "s"}</div>
        {listing.rooms.length > 0 && <div className="flex flex-col gap-2">{listing.rooms.map((room) => <div key={room.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border px-3 py-2"><div><p className="text-sm font-medium">{room.title}</p><p className="text-xs text-muted-foreground">{room.monthlyRent} TND / mois · {room.isAvailable ? "disponible" : "indisponible"}</p></div><Button size="sm" variant="outline" disabled={busy} onClick={() => void setRoomAvailability(room.id, !room.isAvailable)}>{room.isAvailable ? "Masquer" : "Rendre disponible"}</Button></div>)}</div>}
        {editing && <form onSubmit={updateListing} className="rounded-xl border border-border p-4"><FieldGroup className="grid gap-4 sm:grid-cols-2"><Field><FieldLabel htmlFor={`edit-title-${listing.id}`}>Titre</FieldLabel><Input id={`edit-title-${listing.id}`} name="title" defaultValue={listing.title} required maxLength={180} /></Field><Field><FieldLabel htmlFor={`edit-city-${listing.id}`}>Ville</FieldLabel><Input id={`edit-city-${listing.id}`} name="city" defaultValue={listing.city} required maxLength={100} /></Field><Field><FieldLabel htmlFor={`edit-neighborhood-${listing.id}`}>Quartier</FieldLabel><Input id={`edit-neighborhood-${listing.id}`} name="neighborhood" defaultValue={listing.neighborhood} maxLength={120} /></Field><Field><FieldLabel htmlFor={`edit-rent-${listing.id}`}>Loyer (TND)</FieldLabel><Input id={`edit-rent-${listing.id}`} name="monthlyRent" type="number" min="0" step="0.01" defaultValue={listing.monthlyRent} required /></Field><Field><FieldLabel htmlFor={`edit-rooms-${listing.id}`}>Chambres disponibles</FieldLabel><Input id={`edit-rooms-${listing.id}`} name="availableRooms" type="number" min="0" max="20" defaultValue={listing.availableRooms} required /></Field><Field><FieldLabel htmlFor={`edit-movein-${listing.id}`}>Date d&apos;entrée</FieldLabel><Input id={`edit-movein-${listing.id}`} name="moveInDate" type="date" defaultValue={listing.moveInDate ?? ""} /></Field></FieldGroup><Field className="mt-4"><FieldLabel htmlFor={`edit-description-${listing.id}`}>Description</FieldLabel><Textarea id={`edit-description-${listing.id}`} name="description" rows={3} defaultValue={listing.description} required maxLength={5000} /></Field><div className="mt-4 flex flex-wrap gap-2"><Button type="submit" size="sm" disabled={busy}>{busy && <Loader2 data-icon="inline-start" className="animate-spin" />}Enregistrer</Button><Button type="button" size="sm" variant="outline" onClick={() => setEditing(false)}>Annuler</Button></div></form>}
        {addingRoom && <form onSubmit={addRoom} className="rounded-xl border border-border p-4"><FieldGroup className="grid gap-4 sm:grid-cols-2"><Field><FieldLabel htmlFor={`room-title-${listing.id}`}>Nom de la chambre</FieldLabel><Input id={`room-title-${listing.id}`} name="title" required maxLength={120} placeholder="Chambre côté jardin" /></Field><Field><FieldLabel htmlFor={`room-rent-${listing.id}`}>Loyer (TND / mois)</FieldLabel><Input id={`room-rent-${listing.id}`} name="monthlyRent" type="number" min="0" step="0.01" required /></Field></FieldGroup><Field className="mt-4"><FieldLabel htmlFor={`room-description-${listing.id}`}>Détails</FieldLabel><Textarea id={`room-description-${listing.id}`} name="description" rows={2} /></Field><div className="mt-4 flex gap-2"><Button type="submit" size="sm" disabled={busy}>Ajouter la chambre</Button><Button type="button" size="sm" variant="outline" onClick={() => setAddingRoom(false)}>Annuler</Button></div></form>}
        {error && <Alert variant="destructive"><AlertTitle>Action impossible</AlertTitle><AlertDescription>{error}</AlertDescription></Alert>}
      </CardContent>
      <CardFooter className="flex flex-wrap gap-2 border-t border-border/60 pt-4">
        <Button size="sm" variant="outline" disabled={busy} onClick={() => setEditing((value) => !value)}><Pencil data-icon="inline-start" />Modifier</Button>
        <Button size="sm" variant="outline" disabled={busy || listing.status === "closed"} onClick={() => void changeStatus()}><Power data-icon="inline-start" />{listing.status === "published" ? "Mettre en pause" : "Publier"}</Button>
        <Button size="sm" variant="outline" disabled={busy || listing.status === "closed"} onClick={() => setAddingRoom((value) => !value)}><Plus data-icon="inline-start" />Ajouter une chambre</Button>
        <Button size="sm" variant="destructive" disabled={busy || listing.status === "closed"} onClick={() => void closeListing()}><Trash2 data-icon="inline-start" />Clôturer</Button>
      </CardFooter>
    </Card>
  )
}

export function MyListingsPanel({
  listings,
  error,
  isLoading,
  onRefresh,
}: {
  listings: ColocationListing[]
  error?: unknown
  isLoading: boolean
  onRefresh: () => void
}) {
  return (
    <div className="flex flex-col gap-5">
      <div><h2 className="text-2xl font-semibold">Mes annonces</h2><p className="mt-1 text-sm text-muted-foreground">Modifiez vos logements et gérez la disponibilité des chambres.</p></div>
      {Boolean(error) && <Alert variant="destructive"><AlertTitle>Impossible de charger vos annonces</AlertTitle><AlertDescription>{getErrorMessage(error)}</AlertDescription></Alert>}
      {isLoading ? <div className="grid gap-4 md:grid-cols-2">{[1, 2].map((item) => <Skeleton key={item} className="h-64 rounded-xl" />)}</div> : listings.length > 0 ? <div className="grid gap-4 lg:grid-cols-2">{listings.map((listing) => <ListingManagerCard key={listing.id} listing={listing} onChanged={onRefresh} />)}</div> : <Empty className="min-h-56 border"><EmptyHeader><EmptyMedia variant="icon"><BedDouble /></EmptyMedia><EmptyTitle>Aucune annonce à gérer</EmptyTitle><EmptyDescription>Publiez un logement pour commencer à recevoir des demandes.</EmptyDescription></EmptyHeader></Empty>}
    </div>
  )
}
