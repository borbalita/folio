import { Pencil, Trash2 } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/button'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import { api, type Trip, type TripInput, type TripWithSpend } from '@/lib/api'
import { formatIsoDay } from '@/lib/format'
import { describeApiError } from '@/lib/http'
import { TripForm } from './TripForm'
import { TripExpenses, TripSpend } from './TripSpend'

interface Props {
  open: boolean
  onOpenChange: (open: boolean) => void
  trips: TripWithSpend[]
  /** Called after any trip change; the server reclassifies the trip's date range. */
  onChanged: () => Promise<void>
}

export function TripsDialog({ open, onOpenChange, trips, onChanged }: Props) {
  const [editing, setEditing] = useState<Trip | 'new' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [confirming, setConfirming] = useState<string | null>(null)
  const [expanded, setExpanded] = useState<string | null>(null)

  async function save(input: TripInput) {
    if (editing === 'new') {
      await api.createTrip(input)
    } else if (editing) {
      await api.updateTrip(editing.id, input)
    }
    setEditing(null)
    await onChanged()
  }

  async function remove(trip: Trip) {
    setConfirming(null)
    setError(null)
    try {
      await api.deleteTrip(trip.id)
      await onChanged()
    } catch (caught) {
      setError(describeApiError(caught))
    }
  }

  return (
    <Sheet
      open={open}
      onOpenChange={(next) => {
        setEditing(null)
        setConfirming(null)
        onOpenChange(next)
      }}
    >
      <SheetContent side="right" className="overflow-y-auto">
        <SheetHeader>
          <SheetTitle>Trips</SheetTitle>
          <SheetDescription>Expenses within a trip's dates count as vacation.</SheetDescription>
        </SheetHeader>
        <div className="flex flex-col gap-3 px-4 pb-4">
          {editing === null ? (
            <Button size="sm" className="self-start" onClick={() => setEditing('new')}>
              Add trip
            </Button>
          ) : (
            <TripForm
              key={editing === 'new' ? 'new' : editing.id}
              trip={editing === 'new' ? null : editing}
              onSave={save}
              onCancel={() => setEditing(null)}
            />
          )}
          {error ? <p className="text-xs text-destructive">{error}</p> : null}
          {trips.length === 0 ? (
            <p className="text-sm text-muted-foreground">No trips yet.</p>
          ) : (
            <ul className="flex flex-col divide-y">
              {trips.map((trip) => (
                <li key={trip.id} className="flex items-start justify-between gap-2 py-2">
                  <div className="min-w-0 flex-1">
                    <button
                      type="button"
                      className="block max-w-full truncate text-left font-medium hover:underline"
                      aria-expanded={expanded === trip.id}
                      aria-label={`Show expenses of trip ${trip.name}`}
                      onClick={() => setExpanded(expanded === trip.id ? null : trip.id)}
                    >
                      {trip.name}
                    </button>
                    <div className="text-xs text-muted-foreground">
                      {formatIsoDay(trip.startDate)} – {formatIsoDay(trip.endDate)}
                    </div>
                    <TripSpend trip={trip} />
                    {expanded === trip.id ? <TripExpenses tripId={trip.id} /> : null}
                  </div>
                  <div className="flex shrink-0 gap-1">
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Edit trip ${trip.name}`}
                      onClick={() => setEditing(trip)}
                    >
                      <Pencil />
                    </Button>
                    {confirming === trip.id ? (
                      <Button
                        variant="destructive"
                        size="sm"
                        aria-label={`Confirm deleting trip ${trip.name}`}
                        onClick={() => void remove(trip)}
                      >
                        Delete
                      </Button>
                    ) : (
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`Delete trip ${trip.name}`}
                        onClick={() => setConfirming(trip.id)}
                      >
                        <Trash2 />
                      </Button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}
