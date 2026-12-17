import { type FormEvent, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import type { Trip, TripInput } from '@/lib/api'
import { describeApiError } from '@/lib/http'

interface Props {
  trip: Trip | null
  onSave: (input: TripInput) => Promise<void>
  onCancel: () => void
}

/** Adds a trip, or edits `trip` when given. */
export function TripForm({ trip, onSave, onCancel }: Props) {
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const budget = String(form.get('budget') ?? '').trim()
    setSaving(true)
    setError(null)
    try {
      await onSave({
        name: String(form.get('name') ?? '').trim(),
        startDate: String(form.get('startDate') ?? ''),
        endDate: String(form.get('endDate') ?? ''),
        budget: budget === '' ? null : budget,
      })
    } catch (caught) {
      setError(describeApiError(caught))
      setSaving(false)
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3 rounded-lg border p-3">
      <Label className="flex-col items-start gap-1 text-xs font-normal text-muted-foreground">
        Name
        <Input name="name" required defaultValue={trip?.name} />
      </Label>
      <div className="flex gap-2">
        <Label className="flex-1 flex-col items-start gap-1 text-xs font-normal text-muted-foreground">
          Start date
          <Input name="startDate" type="date" required defaultValue={trip?.startDate} />
        </Label>
        <Label className="flex-1 flex-col items-start gap-1 text-xs font-normal text-muted-foreground">
          End date
          <Input name="endDate" type="date" required defaultValue={trip?.endDate} />
        </Label>
      </div>
      <Label className="flex-col items-start gap-1 text-xs font-normal text-muted-foreground">
        Budget (optional)
        <Input
          name="budget"
          type="number"
          min="0"
          step="0.01"
          inputMode="decimal"
          defaultValue={trip?.budget ?? ''}
        />
      </Label>
      {error ? <p className="text-xs text-destructive">{error}</p> : null}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" size="sm" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
        <Button type="submit" size="sm" disabled={saving}>
          {trip ? 'Save trip' : 'Add trip'}
        </Button>
      </div>
    </form>
  )
}
