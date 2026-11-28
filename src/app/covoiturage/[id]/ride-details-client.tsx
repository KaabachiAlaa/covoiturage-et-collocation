"use client"

import Link from "next/link"
import { useState } from "react"
import useSWR from "swr"
import { ArrowLeft, CalendarDays, CarFront, Loader2, MapPin, ShieldCheck } from "lucide-react"
import { SiteHeader } from "@/components/layout/site-header"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { ridesService } from "@/services/rides.service"
import { createBooking } from "@/services/bookings.service"
import { getErrorMessage } from "@/services/api-client"
import { tokenStore } from "@/services/token-store"

function formatDate(value: string) {
  return new Intl.DateTimeFormat("fr-TN", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value))
}

export default function RideDetailsClient({ id }: { id: string }) {
  const rideId = Number(id)
  const { data: ride, error: loadError, isLoading } = useSWR(
    Number.isInteger(rideId) && rideId > 0 ? ["ride", rideId] : null,
    () => ridesService.getById(rideId),
  )
  const [seats, setSeats] = useState(1)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")

  async function requestBooking() {
    if (!tokenStore.getAccessToken() && !tokenStore.getRefreshToken()) {
      setError("Connectez-vous avant de demander une réservation.")
      return
    }
    setBusy(true)
    setError("")
    setMessage("")
    try {
      const booking = await createBooking(rideId, seats)
      setMessage(`Votre demande de réservation #${booking.bookingId} a été envoyée.`)
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen bg-background">
      <SiteHeader />
      <main className="mx-auto max-w-4xl px-5 py-10 lg:px-8">
        <Link href="/covoiturage" className="inline-flex items-center gap-2 text-sm text-muted-foreground">
          <ArrowLeft className="size-4" /> Retour aux trajets
        </Link>
        {isLoading ? (
          <div className="flex justify-center py-24"><Loader2 className="size-7 animate-spin text-primary" /></div>
        ) : loadError || !ride ? (
          <Card className="mt-8"><CardContent className="p-8 text-center"><h1 className="text-2xl font-semibold">Trajet introuvable</h1><p className="mt-2 text-muted-foreground">{loadError ? getErrorMessage(loadError) : "Ce trajet n'est plus disponible."}</p></CardContent></Card>
        ) : (
          <Card className="mt-8">
            <CardContent className="p-7 md:p-10">
              <div className="flex items-start justify-between gap-4">
                <div><p className="text-sm font-semibold text-primary">Détail du trajet</p><h1 className="mt-3 text-3xl font-semibold">{ride.startAddress} → {ride.endAddress}</h1><p className="mt-2 text-muted-foreground">Conducteur : {ride.driverName}</p></div>
                <ShieldCheck className="size-8 shrink-0 text-primary" />
              </div>
              <div className="mt-8 grid gap-4 sm:grid-cols-3">
                <div className="rounded-2xl bg-muted/50 p-4"><MapPin className="size-5 text-primary" /><p className="mt-3 text-sm font-medium">Itinéraire</p><p className="mt-1 text-sm text-muted-foreground">{ride.startAddress} — {ride.endAddress}</p></div>
                <div className="rounded-2xl bg-muted/50 p-4"><CalendarDays className="size-5 text-primary" /><p className="mt-3 text-sm font-medium">Date et heure</p><p className="mt-1 text-sm text-muted-foreground">{formatDate(ride.departureTime)}</p></div>
                <div className="rounded-2xl bg-muted/50 p-4"><CarFront className="size-5 text-primary" /><p className="mt-3 text-sm font-medium">Places et tarif</p><p className="mt-1 text-sm text-muted-foreground">{ride.availableSeats} places · {ride.pricePerSeat} TND / place</p></div>
              </div>
              <div className="mt-8 flex flex-col gap-4 border-t border-border pt-6 sm:flex-row sm:items-end">
                <label className="text-sm font-medium">Nombre de places<Input type="number" min={1} max={ride.availableSeats} value={seats} onChange={(event) => setSeats(Math.min(ride.availableSeats, Math.max(1, Number(event.target.value))))} className="mt-2 w-36" /></label>
                <Button disabled={busy || ride.availableSeats < 1} onClick={requestBooking}>{busy && <Loader2 className="mr-2 size-4 animate-spin" />}Demander une réservation</Button>
                <Button asChild variant="outline"><Link href="/connexion">Se connecter</Link></Button>
              </div>
              {message && <p role="status" className="mt-4 text-sm text-primary">{message}</p>}
              {error && <p role="alert" className="mt-4 text-sm text-destructive">{error}</p>}
            </CardContent>
          </Card>
        )}
      </main>
    </div>
  )
}
