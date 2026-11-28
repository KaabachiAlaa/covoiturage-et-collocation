"use client"

import { useState } from "react"
import { Check, Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { getErrorMessage } from "@/services/api-client"
import { ridesService } from "@/services/rides.service"

export function PublishRideForm() {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    setBusy(true)
    setError("")
    setMessage("")
    try {
      await ridesService.create({
        startLatitude: Number(data.get("startLatitude")),
        startLongitude: Number(data.get("startLongitude")),
        startAddress: String(data.get("departure")),
        endLatitude: Number(data.get("endLatitude")),
        endLongitude: Number(data.get("endLongitude")),
        endAddress: String(data.get("arrival")),
        departureTime: new Date(String(data.get("date"))).toISOString(),
        totalSeats: Number(data.get("seats")),
        pricePerSeat: Number(data.get("price")),
        waitingTimeMinutes: Number(data.get("waiting")),
        ridePreferences: {
          musicAllowed: data.get("music") === "on",
          noSmoking: data.get("smoking") === "on",
          petsWelcomed: false,
          openToConversation: true,
        },
      })
      setMessage("Votre trajet a été publié.")
      form.reset()
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader><CardTitle>Informations du trajet</CardTitle></CardHeader>
      <CardContent>
        <form onSubmit={submit} className="flex flex-col gap-6">
          <FieldGroup className="grid gap-4 md:grid-cols-2">
            <Field><FieldLabel htmlFor="ride-departure-address">Adresse de départ</FieldLabel><Input id="ride-departure-address" name="departure" required maxLength={300} placeholder="Tunis, centre-ville" /></Field>
            <Field><FieldLabel htmlFor="ride-arrival-address">Adresse d&apos;arrivée</FieldLabel><Input id="ride-arrival-address" name="arrival" required maxLength={300} placeholder="Sousse, gare" /></Field>
            <Field><FieldLabel htmlFor="ride-start-latitude">Latitude départ</FieldLabel><Input id="ride-start-latitude" name="startLatitude" required type="number" min="-90" max="90" step="any" placeholder="36.8065" /></Field>
            <Field><FieldLabel htmlFor="ride-start-longitude">Longitude départ</FieldLabel><Input id="ride-start-longitude" name="startLongitude" required type="number" min="-180" max="180" step="any" placeholder="10.1815" /></Field>
            <Field><FieldLabel htmlFor="ride-end-latitude">Latitude arrivée</FieldLabel><Input id="ride-end-latitude" name="endLatitude" required type="number" min="-90" max="90" step="any" placeholder="35.8256" /></Field>
            <Field><FieldLabel htmlFor="ride-end-longitude">Longitude arrivée</FieldLabel><Input id="ride-end-longitude" name="endLongitude" required type="number" min="-180" max="180" step="any" placeholder="10.63699" /></Field>
            <Field><FieldLabel htmlFor="ride-departure-time">Date et heure</FieldLabel><Input id="ride-departure-time" name="date" required type="datetime-local" /></Field>
            <Field><FieldLabel htmlFor="ride-total-seats">Places passagers</FieldLabel><Input id="ride-total-seats" name="seats" required type="number" min="1" max="8" defaultValue="3" /></Field>
            <Field><FieldLabel htmlFor="ride-price">Prix par place (TND)</FieldLabel><Input id="ride-price" name="price" required type="number" min="0" step="0.01" /></Field>
            <Field><FieldLabel htmlFor="ride-waiting-time">Temps d&apos;attente (minutes)</FieldLabel><Input id="ride-waiting-time" name="waiting" required type="number" min="0" defaultValue="10" /></Field>
          </FieldGroup>
          <fieldset className="flex flex-wrap gap-5 text-sm"><legend className="mb-2 font-medium">Préférences du trajet</legend><label className="flex items-center gap-2"><input type="checkbox" name="music" className="size-4 accent-primary" /> Musique acceptée</label><label className="flex items-center gap-2"><input type="checkbox" name="smoking" defaultChecked className="size-4 accent-primary" /> Non-fumeur</label></fieldset>
          {error && <p role="alert" className="rounded-lg bg-destructive/10 p-3 text-sm text-destructive">{error}</p>}
          {message && <p role="status" className="rounded-lg bg-primary/10 p-3 text-sm text-primary"><Check className="mr-2 inline size-4" />{message}</p>}
          <Button type="submit" disabled={busy}>{busy ? <Loader2 data-icon="inline-start" className="animate-spin" /> : null}Publier le trajet</Button>
        </form>
      </CardContent>
    </Card>
  )
}
