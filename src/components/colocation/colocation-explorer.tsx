"use client"

import Link from "next/link"
import { useState, useSyncExternalStore } from "react"
import useSWR from "swr"
import { toast } from "sonner"
import { ArrowLeft, BedDouble, CalendarDays, Check, Home, Loader2, Plus, Search, Users } from "lucide-react"
import { SiteHeader } from "@/components/layout/site-header"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { colocationsService } from "@/services/colocations.service"
import { getErrorMessage } from "@/services/api-client"
import { tokenStore } from "@/services/token-store"
import { usersService } from "@/services/users.service"
import { ListingRequestDialog } from "@/components/colocation/listing-request-dialog"
import { MyListingsPanel } from "@/components/colocation/my-listings-panel"
import { RoommateRequestDialog } from "@/components/colocation/roommate-request-dialog"
import type { ColocationListing, ColocationRequest, RoommateProfile } from "@/types/colocation"

function formatDate(value?: string | null) {
  if (!value) return "Date flexible"
  return new Intl.DateTimeFormat("fr-TN", { dateStyle: "medium" }).format(new Date(value))
}

function hasSession() {
  return Boolean(tokenStore.getAccessToken() || tokenStore.getRefreshToken())
}

function ErrorNotice({ error }: { error: unknown }) {
  return <Alert variant="destructive"><AlertTitle>Une erreur est survenue</AlertTitle><AlertDescription>{getErrorMessage(error)}</AlertDescription></Alert>
}

function LoginRequired() {
  return <Card><CardContent className="flex flex-col items-center p-8 text-center"><h2 className="text-lg font-semibold">Connexion requise</h2><p className="mt-2 text-sm text-muted-foreground">Connectez-vous pour gérer vos annonces, votre profil ou vos demandes.</p><Button asChild className="mt-5"><Link href="/connexion">Se connecter</Link></Button></CardContent></Card>
}

function ListingCard({ listing, isOwner, onRequest }: { listing: ColocationListing; isOwner: boolean; onRequest: () => void }) {
  return (
    <Card className="flex h-full flex-col border-border/70 shadow-sm">
      <CardHeader>
        <div className="flex items-start justify-between gap-4">
          <div><Badge variant="secondary" className="mb-3">{listing.city}{listing.neighborhood ? ` · ${listing.neighborhood}` : ""}</Badge><CardTitle className="text-xl">{listing.title}</CardTitle><CardDescription className="mt-2">Proposé par {listing.ownerName}</CardDescription></div>
          <div className="rounded-xl bg-primary/10 p-3 text-primary"><Home aria-hidden="true" /></div>
        </div>
      </CardHeader>
      <CardContent className="flex-1">
        <p className="line-clamp-3 text-sm leading-6 text-muted-foreground">{listing.description}</p>
        <div className="mt-5 grid grid-cols-2 gap-3 text-sm">
          <div className="flex items-center gap-2"><BedDouble aria-hidden="true" className="size-4 text-primary" />{listing.availableRooms} chambre{listing.availableRooms === 1 ? "" : "s"}</div>
          <div className="flex items-center gap-2"><CalendarDays aria-hidden="true" className="size-4 text-primary" />{formatDate(listing.moveInDate)}</div>
        </div>
        {listing.rooms.length > 0 && <div className="mt-4 flex flex-wrap gap-2">{listing.rooms.filter((room) => room.isAvailable).map((room) => <Badge key={room.id} variant="outline">{room.title} · {room.monthlyRent} TND</Badge>)}</div>}
      </CardContent>
      <CardFooter className="flex items-center justify-between border-t border-border/60 pt-5">
        <p className="text-lg font-semibold">{listing.monthlyRent} <span className="text-sm font-normal text-muted-foreground">TND / mois</span></p>
        {isOwner ? <Badge variant="outline">Votre annonce</Badge> : <Button size="sm" onClick={onRequest}>Voir et demander</Button>}
      </CardFooter>
    </Card>
  )
}

function ListingForm({ onCreated, onCancel }: { onCreated: () => void; onCancel: () => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError("")
    const data = new FormData(event.currentTarget)
    try {
      await colocationsService.createListing({
        title: String(data.get("title")), description: String(data.get("description")),
        city: String(data.get("city")), neighborhood: String(data.get("neighborhood") ?? ""),
        monthlyRent: Number(data.get("monthlyRent")), availableRooms: Number(data.get("availableRooms")),
        moveInDate: String(data.get("moveInDate") ?? "") || undefined,
        rooms: String(data.get("roomTitle") ?? "").trim() ? [{ title: String(data.get("roomTitle")), monthlyRent: Number(data.get("roomRent") || data.get("monthlyRent")) }] : [],
      })
      toast.success("Votre annonce est en ligne.")
      onCreated()
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="border-primary/20 bg-primary/[0.025]">
      <CardHeader><CardTitle>Publier une annonce</CardTitle><CardDescription>Décrivez le logement et les chambres disponibles.</CardDescription></CardHeader>
      <CardContent>
        <form onSubmit={submit} className="flex flex-col gap-5">
          <FieldGroup className="grid gap-4 md:grid-cols-2">
            <Field><FieldLabel htmlFor="listing-title">Titre</FieldLabel><Input id="listing-title" name="title" required maxLength={180} placeholder="Chambre lumineuse près du métro" /></Field>
            <Field><FieldLabel htmlFor="listing-city">Ville</FieldLabel><Input id="listing-city" name="city" required maxLength={100} placeholder="Tunis" /></Field>
            <Field><FieldLabel htmlFor="listing-neighborhood">Quartier</FieldLabel><Input id="listing-neighborhood" name="neighborhood" maxLength={120} placeholder="Centre-ville" /></Field>
            <Field><FieldLabel htmlFor="listing-rent">Loyer mensuel (TND)</FieldLabel><Input id="listing-rent" name="monthlyRent" type="number" min="0" step="0.01" required /></Field>
            <Field><FieldLabel htmlFor="listing-rooms">Chambres disponibles</FieldLabel><Input id="listing-rooms" name="availableRooms" type="number" min="1" max="20" defaultValue="1" required /></Field>
            <Field><FieldLabel htmlFor="listing-date">Date d&apos;entrée souhaitée</FieldLabel><Input id="listing-date" name="moveInDate" type="date" /></Field>
            <Field><FieldLabel htmlFor="listing-room-title">Première chambre</FieldLabel><Input id="listing-room-title" name="roomTitle" defaultValue="Chambre disponible" maxLength={120} /></Field>
            <Field><FieldLabel htmlFor="listing-room-rent">Loyer de la chambre (TND)</FieldLabel><Input id="listing-room-rent" name="roomRent" type="number" min="0" step="0.01" placeholder="Identique au loyer de l'annonce" /></Field>
          </FieldGroup>
          <Field><FieldLabel htmlFor="listing-description">Description</FieldLabel><Textarea id="listing-description" name="description" required maxLength={5000} rows={4} placeholder="Présentez le logement, les charges et l'ambiance recherchée." /></Field>
          {error && <ErrorNotice error={error} />}
          <div className="flex flex-wrap gap-3"><Button type="submit" disabled={busy}>{busy ? <Loader2 data-icon="inline-start" className="animate-spin" /> : <Plus data-icon="inline-start" />}Publier l&apos;annonce</Button><Button type="button" variant="outline" onClick={onCancel}>Annuler</Button></div>
        </form>
      </CardContent>
    </Card>
  )
}

function RequestsPanel({
  sentListings, receivedListings, roommateRequests, onDecision,
}: {
  sentListings: ColocationRequest[]
  receivedListings: ColocationRequest[]
  roommateRequests: ColocationRequest[]
  onDecision: (kind: "listing" | "roommate", id: number, decision: "accept" | "reject" | "withdraw") => void
}) {
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card><CardHeader><CardTitle>Demandes pour mes annonces</CardTitle><CardDescription>Acceptez ou refusez les demandes des candidats.</CardDescription></CardHeader><CardContent className="flex flex-col gap-3">
        {receivedListings.length === 0 ? <p className="text-sm text-muted-foreground">Aucune demande reçue pour le moment.</p> : receivedListings.map((item) => <div key={item.id} className="rounded-xl border border-border p-4"><div className="flex items-start justify-between gap-3"><div><p className="font-medium">{item.applicantName}</p><p className="text-sm text-muted-foreground">{item.listing?.title} · {item.status}</p></div><Badge variant={item.status === "pending" ? "secondary" : "outline"}>{item.status}</Badge></div>{item.message && <p className="mt-3 text-sm text-muted-foreground">{item.message}</p>}{item.status === "pending" && <div className="mt-3 flex gap-2"><Button size="sm" onClick={() => onDecision("listing", item.id, "accept")}>Accepter</Button><Button size="sm" variant="outline" onClick={() => onDecision("listing", item.id, "reject")}>Refuser</Button></div>}</div>)}
      </CardContent></Card>
      <Card><CardHeader><CardTitle>Mes demandes envoyées</CardTitle><CardDescription>Suivez vos demandes de logement et de rencontre.</CardDescription></CardHeader><CardContent className="flex flex-col gap-3">
        {sentListings.length === 0 && roommateRequests.length === 0 ? <p className="text-sm text-muted-foreground">Vous n&apos;avez pas encore envoyé ou reçu de demande.</p> : <>
          {sentListings.map((item) => <div key={`listing-${item.id}`} className="flex items-center justify-between gap-3 rounded-xl border border-border p-4"><div><p className="font-medium">{item.listing?.title}</p><p className="text-sm text-muted-foreground">{item.listing?.city} · {item.status}</p></div><div className="flex items-center gap-2"><Badge variant="outline">{item.status}</Badge>{item.status === "pending" && <Button size="sm" variant="ghost" onClick={() => onDecision("listing", item.id, "withdraw")}>Retirer</Button>}</div></div>)}
          {roommateRequests.filter((item) => item.direction === "sent").map((item) => <div key={`roommate-${item.id}`} className="flex items-center justify-between gap-3 rounded-xl border border-border p-4"><div><p className="font-medium">Demande à {item.recipientName}</p><p className="text-sm text-muted-foreground">{item.status}</p></div><div className="flex items-center gap-2"><Badge variant="outline">{item.status}</Badge>{item.status === "pending" && <Button size="sm" variant="ghost" onClick={() => onDecision("roommate", item.id, "withdraw")}>Retirer</Button>}</div></div>)}
          {roommateRequests.filter((item) => item.direction === "received").map((item) => <div key={`incoming-roommate-${item.id}`} className="flex items-center justify-between gap-3 rounded-xl border border-border p-4"><div><p className="font-medium">Demande de {item.senderName}</p><p className="text-sm text-muted-foreground">{item.message || item.status}</p></div>{item.status === "pending" ? <div className="flex gap-2"><Button size="sm" onClick={() => onDecision("roommate", item.id, "accept")}>Accepter</Button><Button size="sm" variant="outline" onClick={() => onDecision("roommate", item.id, "reject")}>Refuser</Button></div> : <Badge variant="outline">{item.status}</Badge>}</div>)}
        </>}
      </CardContent></Card>
    </div>
  )
}

export function ColocationExplorer() {
  const [activeTab, setActiveTab] = useState("listings")
  const [cityDraft, setCityDraft] = useState("")
  const [cityFilter, setCityFilter] = useState("")
  const [minRent, setMinRent] = useState("")
  const [maxRent, setMaxRent] = useState("")
  const [minRentDraft, setMinRentDraft] = useState("")
  const [maxRentDraft, setMaxRentDraft] = useState("")
  const [listingPage, setListingPage] = useState(1)
  const [listingFormOpen, setListingFormOpen] = useState(false)
  const [selectedListing, setSelectedListing] = useState<ColocationListing | null>(null)
  const [selectedRoommate, setSelectedRoommate] = useState<RoommateProfile | null>(null)
  const [roommateCity, setRoommateCity] = useState("")
  const [roommateError, setRoommateError] = useState("")
  const isAuthenticated = useSyncExternalStore(tokenStore.subscribe, hasSession, () => false)
  const { data: profile, error: profileError } = useSWR(isAuthenticated ? "colocation-current-user" : null, () => usersService.getProfile())
  const listingKey = ["colocation-listings", cityFilter, minRent, maxRent, listingPage]
  const { data: listings, error: listingsError, isLoading: listingsLoading, mutate: mutateListings } = useSWR(
    listingKey,
    () => colocationsService.listings({ city: cityFilter || undefined, minRent: minRent ? Number(minRent) : undefined, maxRent: maxRent ? Number(maxRent) : undefined, page: listingPage, pageSize: 30 }),
  )
  const { data: myListings, error: myListingsError, isLoading: myListingsLoading, mutate: mutateMyListings } = useSWR(
    activeTab === "my-listings" && isAuthenticated ? "my-colocation-listings" : null,
    () => colocationsService.listings({ mine: true, page: 1, pageSize: 50 }),
  )
  const { data: roommateProfile, error: roommateProfileError, mutate: mutateProfile } = useSWR(
    activeTab === "roommates" && isAuthenticated ? "roommate-profile" : null,
    () => colocationsService.roommateProfile(),
  )
  const { data: roommates, error: roommatesError, isLoading: roommatesLoading, mutate: mutateRoommates } = useSWR(
    activeTab === "roommates" && isAuthenticated ? ["roommate-search", roommateCity] : null,
    () => colocationsService.roommates(roommateCity || undefined),
  )
  const { data: sentListingRequests, error: sentError, mutate: mutateSent } = useSWR(
    activeTab === "requests" && isAuthenticated ? "colocation-requests-sent" : null,
    () => colocationsService.listingRequests("sent"),
  )
  const { data: receivedListingRequests, error: receivedError, mutate: mutateReceived } = useSWR(
    activeTab === "requests" && isAuthenticated ? "colocation-requests-received" : null,
    () => colocationsService.listingRequests("received"),
  )
  const { data: roommateRequests, error: roommateRequestsError, mutate: mutateRoommateRequests } = useSWR(
    activeTab === "requests" && isAuthenticated ? "roommate-requests" : null,
    () => colocationsService.roommateRequests(),
  )

  async function decide(kind: "listing" | "roommate", id: number, decision: "accept" | "reject" | "withdraw") {
    try {
      if (kind === "listing") await colocationsService.decideListingRequest(id, decision)
      else await colocationsService.decideRoommateRequest(id, decision)
      toast.success("La demande a été mise à jour.")
      await Promise.all([mutateSent(), mutateReceived(), mutateRoommateRequests(), mutateListings()])
    } catch (reason) {
      toast.error(getErrorMessage(reason))
    }
  }

  async function saveRoommateProfile(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setRoommateError("")
    const data = new FormData(event.currentTarget)
    try {
      await colocationsService.saveRoommateProfile({
        city: String(data.get("city")), minMonthlyBudget: Number(data.get("minMonthlyBudget")),
        maxMonthlyBudget: Number(data.get("maxMonthlyBudget")), moveInDate: String(data.get("moveInDate") ?? "") || undefined,
        bio: String(data.get("bio") ?? ""), discoverable: data.get("discoverable") === "on",
      })
      toast.success("Votre profil de recherche est enregistré.")
      await Promise.all([mutateProfile(), mutateRoommates()])
    } catch (reason) {
      setRoommateError(getErrorMessage(reason))
    }
  }

  const hasRequestsError = sentError || receivedError || roommateRequestsError

  return (
    <div className="min-h-screen bg-background">
      <SiteHeader />
      <main>
        <section className="border-b border-border/60 bg-[radial-gradient(circle_at_80%_18%,oklch(0.94_0.07_75),transparent_36%),linear-gradient(110deg,oklch(0.98_0.012_80),oklch(0.99_0_0))]">
          <div className="mx-auto max-w-6xl px-5 py-10 lg:px-8 lg:py-16">
            <Link href="/" className="inline-flex items-center gap-2 text-sm font-medium text-muted-foreground hover:text-foreground"><ArrowLeft className="size-4" /> Retour à l&apos;accueil</Link>
            <div className="mt-10 grid items-end gap-8 md:grid-cols-[1fr_auto]">
              <div><Badge variant="secondary"><Home data-icon="inline-start" /> Colocation en Tunisie</Badge><h1 className="mt-5 max-w-3xl text-balance font-heading text-4xl font-semibold leading-tight tracking-tight md:text-5xl">Trouvez votre place, et les bonnes personnes avec qui la partager.</h1><p className="mt-4 max-w-2xl text-base leading-7 text-muted-foreground">Parcourez les annonces, présentez-vous aux colocataires et gérez vos demandes au même endroit.</p></div>
              <div className="flex flex-wrap gap-3">{isAuthenticated ? <><Button variant="outline" onClick={() => setActiveTab("roommates")}><Users data-icon="inline-start" />Trouver un colocataire</Button><Button onClick={() => { setActiveTab("my-listings"); setListingFormOpen(true) }}><Plus data-icon="inline-start" />Publier une annonce</Button></> : <Button asChild><Link href="/connexion">Se connecter pour participer</Link></Button>}</div>
            </div>
          </div>
        </section>
        <section className="mx-auto max-w-6xl px-5 py-10 lg:px-8 lg:py-14">
          {isAuthenticated && profileError && <div className="mb-5"><ErrorNotice error={profileError} /></div>}
          <Tabs value={activeTab} onValueChange={setActiveTab}>
            <TabsList className="mb-7 flex w-full flex-wrap justify-start sm:w-auto"><TabsTrigger value="listings"><Home data-icon="inline-start" />Annonces</TabsTrigger><TabsTrigger value="roommates"><Users data-icon="inline-start" />Colocataires</TabsTrigger><TabsTrigger value="requests"><Check data-icon="inline-start" />Mes demandes</TabsTrigger><TabsTrigger value="my-listings"><BedDouble data-icon="inline-start" />Mes logements</TabsTrigger></TabsList>
            <TabsContent value="listings" className="flex flex-col gap-6">
              <Card><CardContent className="p-4 md:p-5"><form onSubmit={(event) => { event.preventDefault(); setCityFilter(cityDraft.trim()); setMinRent(minRentDraft); setMaxRent(maxRentDraft); setListingPage(1) }} className="grid gap-4 sm:grid-cols-[1fr_160px_160px_auto]"><Field><FieldLabel htmlFor="search-city">Ville</FieldLabel><Input id="search-city" value={cityDraft} onChange={(event) => setCityDraft(event.target.value)} placeholder="Tunis, Sousse, Sfax..." /></Field><Field><FieldLabel htmlFor="min-rent">Budget min (TND / mois)</FieldLabel><Input id="min-rent" type="number" min="0" value={minRentDraft} onChange={(event) => setMinRentDraft(event.target.value)} placeholder="200" /></Field><Field><FieldLabel htmlFor="max-rent">Budget max (TND / mois)</FieldLabel><Input id="max-rent" type="number" min="0" value={maxRentDraft} onChange={(event) => setMaxRentDraft(event.target.value)} placeholder="600" /></Field><Button type="submit" className="sm:mt-auto"><Search data-icon="inline-start" />Rechercher</Button></form></CardContent></Card>
              <div className="flex items-end justify-between gap-4"><div><h2 className="text-2xl font-semibold">Logements disponibles</h2><p className="mt-1 text-sm text-muted-foreground">{listings?.totalCount ?? 0} annonce{listings?.totalCount === 1 ? "" : "s"} publiée{listings?.totalCount === 1 ? "" : "s"}</p></div><Button variant="outline" onClick={() => { if (isAuthenticated) { setActiveTab("my-listings"); setListingFormOpen(true) } else { setActiveTab("my-listings") } }}><Plus data-icon="inline-start" />Proposer un logement</Button></div>
              {listingsError && <ErrorNotice error={listingsError} />}
              {listingsLoading ? <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">{[1, 2, 3].map((item) => <Skeleton key={item} className="h-72 rounded-xl" />)}</div> : listings?.items.length ? <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">{listings.items.map((listing) => <ListingCard key={listing.id} listing={listing} isOwner={listing.ownerId === profile?.id} onRequest={() => setSelectedListing(listing)} />)}</div> : <Empty className="min-h-64 border"><EmptyHeader><EmptyMedia variant="icon"><Home /></EmptyMedia><EmptyTitle>Aucune annonce pour le moment</EmptyTitle><EmptyDescription>Essayez une autre ville ou publiez le premier logement.</EmptyDescription></EmptyHeader>{isAuthenticated ? <Button variant="outline" onClick={() => { setActiveTab("my-listings"); setListingFormOpen(true) }}><Plus data-icon="inline-start" />Publier une annonce</Button> : <Button asChild variant="outline"><Link href="/connexion">Connectez-vous pour publier</Link></Button>}</Empty>}
              {listings && listings.totalPages > 1 && <nav aria-label="Pagination des annonces" className="flex items-center justify-center gap-3"><Button type="button" variant="outline" size="sm" disabled={listingPage <= 1} onClick={() => setListingPage((page) => page - 1)}>Précédent</Button><span className="text-sm text-muted-foreground">Page {listings.page} sur {listings.totalPages}</span><Button type="button" variant="outline" size="sm" disabled={listingPage >= listings.totalPages} onClick={() => setListingPage((page) => page + 1)}>Suivant</Button></nav>}
            </TabsContent>
            <TabsContent value="roommates" className="flex flex-col gap-6">
              {!isAuthenticated ? <LoginRequired /> : <div className="grid gap-6 lg:grid-cols-[.9fr_1.1fr]">
                <Card><CardHeader><CardTitle>Votre profil de recherche</CardTitle><CardDescription>Indiquez votre budget et votre ville pour trouver des profils compatibles. Seuls les profils rendus visibles apparaissent.</CardDescription></CardHeader><CardContent>
                  {roommateProfileError && <ErrorNotice error={roommateProfileError} />}
                  <form key={roommateProfile?.userId ?? "new-roommate-profile"} onSubmit={saveRoommateProfile} className="mt-4 flex flex-col gap-4"><FieldGroup>
                    <Field><FieldLabel htmlFor="roommate-city">Ville recherchée</FieldLabel><Input id="roommate-city" name="city" defaultValue={roommateProfile?.city ?? ""} required maxLength={100} placeholder="Tunis" /></Field>
                    <div className="grid grid-cols-2 gap-3"><Field><FieldLabel htmlFor="budget-min">Budget minimum</FieldLabel><Input id="budget-min" name="minMonthlyBudget" type="number" min="0" step="0.01" defaultValue={roommateProfile?.minMonthlyBudget ?? ""} required /></Field><Field><FieldLabel htmlFor="budget-max">Budget maximum</FieldLabel><Input id="budget-max" name="maxMonthlyBudget" type="number" min="0" step="0.01" defaultValue={roommateProfile?.maxMonthlyBudget ?? ""} required /></Field></div>
                    <Field><FieldLabel htmlFor="roommate-date">Date d&apos;emménagement</FieldLabel><Input id="roommate-date" name="moveInDate" type="date" defaultValue={roommateProfile?.moveInDate ?? ""} /></Field>
                    <Field><FieldLabel htmlFor="roommate-bio">À propos</FieldLabel><Textarea id="roommate-bio" name="bio" rows={3} maxLength={4000} defaultValue={roommateProfile?.bio ?? ""} placeholder="Votre rythme de vie, vos habitudes..." /></Field>
                  </FieldGroup><label className="flex items-center gap-2 text-sm"><input type="checkbox" name="discoverable" defaultChecked={roommateProfile?.discoverable ?? true} className="size-4 accent-primary" />Afficher mon profil dans les recherches</label>
                  {roommateError && <ErrorNotice error={roommateError} />}<Button type="submit">Enregistrer mon profil</Button></form>
                </CardContent></Card>
                <div className="flex flex-col gap-4"><div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between"><div><h2 className="text-2xl font-semibold">Profils compatibles</h2><p className="mt-1 text-sm text-muted-foreground">Les budgets qui se chevauchent sont privilégiés.</p></div><div className="flex gap-2"><Input aria-label="Filtrer les colocataires par ville" value={roommateCity} onChange={(event) => setRoommateCity(event.target.value)} placeholder="Filtrer par ville" /><Button variant="outline" onClick={() => void mutateRoommates()} aria-label="Actualiser les profils"><Search /></Button></div></div>
                  {roommatesError && <ErrorNotice error={roommatesError} />}
                  {roommatesLoading ? <div className="flex flex-col gap-3"><Skeleton className="h-32" /><Skeleton className="h-32" /></div> : roommates?.items.length ? roommates.items.map((profile) => <Card key={profile.userId}><CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between"><div><div className="flex items-center gap-2"><h3 className="font-semibold">{profile.fullName}</h3><Badge variant="outline">{profile.city}</Badge></div><p className="mt-1 text-sm text-muted-foreground">Budget {profile.minMonthlyBudget}–{profile.maxMonthlyBudget} TND · entrée {formatDate(profile.moveInDate)}</p>{profile.bio && <p className="mt-3 text-sm leading-6">{profile.bio}</p>}</div><Button size="sm" onClick={() => setSelectedRoommate(profile)}><Users data-icon="inline-start" />Prendre contact</Button></CardContent></Card>) : <Empty className="min-h-48 border"><EmptyHeader><EmptyMedia variant="icon"><Users /></EmptyMedia><EmptyTitle>Aucun profil visible</EmptyTitle><EmptyDescription>Créez votre profil de recherche ou élargissez votre recherche par ville.</EmptyDescription></EmptyHeader></Empty>}
                </div>
              </div>}
            </TabsContent>
            <TabsContent value="requests" className="flex flex-col gap-5">
              {!isAuthenticated ? <LoginRequired /> : hasRequestsError ? <ErrorNotice error={hasRequestsError} /> : <RequestsPanel sentListings={sentListingRequests ?? []} receivedListings={receivedListingRequests ?? []} roommateRequests={roommateRequests ?? []} onDecision={(kind, id, decision) => void decide(kind, id, decision)} />}
            </TabsContent>
            <TabsContent value="my-listings" className="flex flex-col gap-5">
              {!isAuthenticated ? <LoginRequired /> : <>
                <div className="flex justify-end"><Button onClick={() => setListingFormOpen((open) => !open)}><Plus data-icon="inline-start" />Nouvelle annonce</Button></div>
                {listingFormOpen && <ListingForm onCreated={() => { setListingFormOpen(false); void Promise.all([mutateMyListings(), mutateListings()]) }} onCancel={() => setListingFormOpen(false)} />}
                <MyListingsPanel listings={myListings?.items ?? []} error={myListingsError} isLoading={myListingsLoading} onRefresh={() => { void Promise.all([mutateMyListings(), mutateListings()]) }} />
              </>}
            </TabsContent>
          </Tabs>
          <ListingRequestDialog key={selectedListing?.id ?? "listing-request-closed"} listing={selectedListing} isAuthenticated={isAuthenticated} onClose={() => setSelectedListing(null)} onSubmitted={() => { void Promise.all([mutateSent(), mutateReceived()]) }} />
          <RoommateRequestDialog key={selectedRoommate?.userId ?? "roommate-request-closed"} profile={selectedRoommate} isAuthenticated={isAuthenticated} onClose={() => setSelectedRoommate(null)} onSubmitted={() => { void mutateRoommateRequests() }} />

        </section>
      </main>
    </div>
  )
}
