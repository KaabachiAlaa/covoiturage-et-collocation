"use client"

import { useMemo, useState } from "react"
import Image from "next/image"
import useSWR from "swr"
import { toast } from "sonner"
import { Check, ChevronLeft, ChevronRight, FileCheck2, IdCard, LoaderCircle, RefreshCw, ShieldAlert, UserRound, X } from "lucide-react"
import { SiteHeader } from "@/components/layout/site-header"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { driverModerationService, usersService } from "@/services/users.service"
import { getErrorDetail, getErrorMessage, refreshAccessToken, resolveMediaUrl } from "@/services/api-client"
import { decodeClaims } from "@/services/token-store"
import type { DriverReviewDetails } from "@/types/user"

const PAGE_SIZE = 10

function dateLabel(value?: string | null) {
  if (!value) return "Date inconnue"
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? "Date inconnue" : new Intl.DateTimeFormat("fr-TN", { dateStyle: "medium" }).format(date)
}

function DocumentLink({ label, path }: { label: string; path?: string | null }) {
  const url = resolveMediaUrl(path)
  return (
    <div className="flex min-w-0 flex-col gap-2 rounded-xl border border-border bg-muted/30 p-3">
      <span className="text-sm font-medium">{label}</span>
      {url ? (
        <a href={url} target="_blank" rel="noreferrer" className="group block overflow-hidden rounded-lg bg-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" aria-label={`Ouvrir ${label} dans un nouvel onglet`}>
          <Image src={url} alt={label} width={640} height={360} unoptimized className="h-36 w-full object-contain transition group-hover:scale-[1.02]" />
        </a>
      ) : <p className="flex h-36 items-center justify-center rounded-lg bg-background px-3 text-center text-sm text-muted-foreground">Document non fourni</p>}
    </div>
  )
}

function DriverDetails({ driverId, onChanged }: { driverId: number; onChanged: () => void }) {
  const { data: details, error, isLoading, mutate } = useSWR<DriverReviewDetails>(["driver-review-details", driverId], () => driverModerationService.getDetails(driverId))
  const [action, setAction] = useState<"approve" | "reject" | null>(null)

  async function moderate(nextAction: "approve" | "reject") {
    setAction(nextAction)
    try {
      if (nextAction === "approve") await driverModerationService.approve(driverId)
      else await driverModerationService.reject(driverId)
      toast.success(nextAction === "approve" ? "Dossier conducteur approuvé." : "Dossier conducteur refusé.")
      onChanged()
    } catch (reason) {
      toast.error(getErrorMessage(reason), { description: getErrorDetail(reason) })
    } finally {
      setAction(null)
    }
  }

  if (isLoading) return <Card><CardContent className="flex flex-col gap-4 p-5"><Skeleton className="h-6 w-2/5" /><Skeleton className="h-36 w-full" /><Skeleton className="h-36 w-full" /></CardContent></Card>
  if (error || !details) return <Alert variant="destructive"><ShieldAlert data-icon="inline-start" /><AlertTitle>Impossible d’ouvrir le dossier</AlertTitle><AlertDescription>{getErrorMessage(error)}</AlertDescription><Button variant="outline" size="sm" className="mt-3 w-fit" onClick={() => void mutate()}><RefreshCw data-icon="inline-start" />Réessayer</Button></Alert>

  return (
    <Card className="overflow-hidden">
      <CardHeader className="border-b border-border bg-muted/25">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div><CardTitle>{details.fullName || "Conducteur"}</CardTitle><CardDescription className="mt-1">{details.phoneNumber || "Téléphone non renseigné"} · dossier créé le {dateLabel(details.profileCreationDate)}</CardDescription></div>
          <Badge variant="secondary">À vérifier</Badge>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-5 p-5">
        <div className="grid gap-3 sm:grid-cols-2">
          <DocumentLink label="Photo du conducteur" path={details.driverPhoto} />
          <div className="grid gap-3 sm:col-span-2 sm:grid-cols-2">
            <DocumentLink label="Recto du permis" path={details.driverLicenseFront} />
            <DocumentLink label="Verso du permis" path={details.driverLicenseBack} />
          </div>
        </div>
        <dl className="grid gap-3 rounded-xl border border-border p-4 text-sm sm:grid-cols-2">
          <div><dt className="text-muted-foreground">Expiration du permis</dt><dd className="mt-1 font-medium">{dateLabel(details.driverLicenseExpiryDate)}</dd></div>
          <div><dt className="text-muted-foreground">Véhicule</dt><dd className="mt-1 font-medium">{details.model || "Non renseigné"}{details.color ? ` · ${details.color}` : ""}</dd></div>
          <div><dt className="text-muted-foreground">Immatriculation</dt><dd className="mt-1 font-medium">{details.plate || "Non renseignée"}</dd></div>
          <div><dt className="text-muted-foreground">Places</dt><dd className="mt-1 font-medium">{details.numOfSeats ?? "—"}</dd></div>
        </dl>
        <div className="grid gap-3 sm:grid-cols-2">
          <DocumentLink label="Photo du véhicule" path={details.carPhoto} />
          <DocumentLink label="Carte grise — recto" path={details.carLicenseFront} />
          <DocumentLink label="Carte grise — verso" path={details.carLicenseBack} />
        </div>
        {details.carLicenseExpiryDate && <p className="text-sm text-muted-foreground">Expiration de la carte grise : {dateLabel(details.carLicenseExpiryDate)}</p>}
        <div className="flex flex-col-reverse gap-2 border-t border-border pt-4 sm:flex-row sm:justify-end">
          <Button variant="outline" disabled={Boolean(action)} onClick={() => void moderate("reject")}>
            {action === "reject" ? <LoaderCircle data-icon="inline-start" className="animate-spin" /> : <X data-icon="inline-start" />}
            Refuser le dossier
          </Button>
          <Button disabled={Boolean(action)} onClick={() => void moderate("approve")}>
            {action === "approve" ? <LoaderCircle data-icon="inline-start" className="animate-spin" /> : <Check data-icon="inline-start" />}
            Approuver le dossier
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}

export function DriverRequests() {
  const [page, setPage] = useState(1)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const { data: token, isLoading: checkingSession, mutate: refreshSession } = useSWR("driver-moderation-session", refreshAccessToken, { shouldRetryOnError: false })
  const { data: profile, isLoading: checkingRole, mutate: refreshProfile } = useSWR(token ? ["driver-moderation-profile", token] : null, () => usersService.getProfile(), { shouldRetryOnError: false })
  const claims = useMemo(() => decodeClaims(token ?? null), [token])
  const allowed = profile?.canModerate ?? false
  const { data, error, isLoading, mutate } = useSWR(allowed ? ["pending-driver-requests", page] : null, () => driverModerationService.getPending(page, PAGE_SIZE), { keepPreviousData: true })

  async function refreshAccess() {
    const refreshedToken = await refreshSession()
    if (refreshedToken) await refreshProfile()
  }
  const selected = data?.items.find((driver) => driver.driverProfileId === selectedId)

  function refreshRequests() {
    setSelectedId(null)
    void mutate()
  }

  const startIndex = data?.totalCount ? (page - 1) * PAGE_SIZE + 1 : 0
  const endIndex = Math.min(page * PAGE_SIZE, data?.totalCount ?? 0)

  return (
    <div className="min-h-screen bg-background">
      <SiteHeader />
      <main className="mx-auto flex w-full max-w-7xl flex-col gap-8 px-5 py-10 lg:px-8 lg:py-14">
        <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div><div className="mb-3 inline-flex size-11 items-center justify-center rounded-2xl bg-primary/10 text-primary"><FileCheck2 /></div><p className="text-sm font-semibold text-primary">Espace de modération</p><h1 className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">Dossiers conducteurs</h1><p className="mt-3 max-w-2xl text-muted-foreground">Consultez les pièces justificatives puis approuvez ou refusez les demandes de profil conducteur.</p></div>
          {allowed && <Button variant="outline" onClick={() => void mutate()} disabled={isLoading}><RefreshCw data-icon="inline-start" className={isLoading ? "animate-spin" : ""} />Actualiser</Button>}
        </header>

        {(checkingSession && !token) || (token && checkingRole && !profile) ? <Card><CardContent className="flex flex-col gap-3 p-6"><Skeleton className="h-6 w-48" /><Skeleton className="h-20 w-full" /></CardContent></Card> : !allowed ? (
          <Alert variant="destructive"><ShieldAlert data-icon="inline-start" /><AlertTitle>Accès réservé</AlertTitle><AlertDescription>{claims ? "Votre compte ne possède pas le rôle Admin ou Moderator requis." : "Connectez-vous avec un compte administrateur ou modérateur pour consulter les demandes."}</AlertDescription><Button variant="outline" size="sm" className="mt-3 w-fit" onClick={() => void refreshAccess()}><RefreshCw data-icon="inline-start" />Vérifier la session</Button></Alert>
        ) : error ? (
          <Alert variant="destructive"><ShieldAlert data-icon="inline-start" /><AlertTitle>Chargement impossible</AlertTitle><AlertDescription>{getErrorMessage(error)} {getErrorDetail(error)}</AlertDescription><Button variant="outline" size="sm" className="mt-3 w-fit" onClick={() => void mutate()}><RefreshCw data-icon="inline-start" />Réessayer</Button></Alert>
        ) : (
          <div className="grid items-start gap-6 lg:grid-cols-[minmax(280px,0.8fr)_minmax(0,1.2fr)]">
            <Card>
              <CardHeader><div className="flex items-center justify-between gap-3"><div><CardTitle className="text-lg">En attente</CardTitle><CardDescription className="mt-1">{data?.totalCount ?? 0} dossier{data?.totalCount === 1 ? "" : "s"} à examiner</CardDescription></div><Badge variant="secondary">Page {data?.page ?? page}</Badge></div></CardHeader>
              <CardContent className="flex flex-col gap-3">
                {isLoading ? Array.from({ length: 3 }, (_, index) => <Skeleton key={index} className="h-20 w-full rounded-xl" />) : data?.items.length ? data.items.map((driver) => (
                  <button key={driver.driverProfileId} type="button" onClick={() => setSelectedId(driver.driverProfileId)} aria-pressed={selectedId === driver.driverProfileId} className={`flex w-full items-center gap-3 rounded-xl border p-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${selectedId === driver.driverProfileId ? "border-primary bg-primary/5" : "border-border hover:bg-muted/60"}`}>
                    <span className="flex size-10 shrink-0 items-center justify-center overflow-hidden rounded-full bg-muted text-muted-foreground">{driver.driverPhoto ? <Image src={resolveMediaUrl(driver.driverPhoto) ?? ""} alt="" width={40} height={40} unoptimized className="size-full object-cover" /> : <UserRound className="size-5" />}</span>
                    <span className="min-w-0 flex-1"><span className="block truncate font-medium">{driver.fullName || "Conducteur"}</span><span className="mt-0.5 block truncate text-xs text-muted-foreground">{driver.phoneNumber || "Téléphone non renseigné"}</span><span className="mt-1 block text-xs text-muted-foreground">Dossier du {dateLabel(driver.createdAt)}</span></span>
                    <IdCard className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                  </button>
                )) : <div className="rounded-xl border border-dashed border-border px-4 py-10 text-center"><div className="mx-auto flex size-11 items-center justify-center rounded-full bg-primary/10 text-primary"><Check /></div><p className="mt-3 font-medium">Tout est à jour</p><p className="mt-1 text-sm text-muted-foreground">Aucun dossier conducteur en attente.</p></div>}
                {(data?.totalPages ?? 0) > 1 && <div className="flex items-center justify-between border-t border-border pt-3"><p className="text-xs text-muted-foreground">{startIndex}–{endIndex} sur {data?.totalCount}</p><div className="flex gap-2"><Button size="icon" variant="outline" aria-label="Page précédente" disabled={page <= 1 || isLoading} onClick={() => { setSelectedId(null); setPage((current) => current - 1) }}><ChevronLeft /></Button><Button size="icon" variant="outline" aria-label="Page suivante" disabled={page >= (data?.totalPages ?? 1) || isLoading} onClick={() => { setSelectedId(null); setPage((current) => current + 1) }}><ChevronRight /></Button></div></div>}
              </CardContent>
            </Card>
            {selected ? <DriverDetails key={selected.driverProfileId} driverId={selected.driverProfileId} onChanged={refreshRequests} /> : <Card className="border-dashed"><CardContent className="flex min-h-64 flex-col items-center justify-center px-6 text-center"><span className="flex size-12 items-center justify-center rounded-full bg-muted text-muted-foreground"><IdCard /></span><h2 className="mt-4 font-semibold">Sélectionnez un dossier</h2><p className="mt-1 max-w-sm text-sm text-muted-foreground">Les documents et informations du conducteur apparaîtront ici pour faciliter votre vérification.</p></CardContent></Card>}
          </div>
        )}
      </main>
    </div>
  )
}
