// Chart colors by role (dataviz reference palette; validated with validate_palette.js).
// CSS custom properties in index.css carry the same values for light/dark.
import type { StageKey, UnderusedKey } from './types'

export const css = (name: string) => `var(--${name})`

// Built over time: categorical slots 1-3, fixed order.
export const JOB_TYPE_COLOR = {
  new_building: css('series-1'),
  alteration: css('series-2'),
  demolition: css('series-3'),
} as const

// Pipeline stages are ordinal: one blue ramp, light -> dark as projects get closer to done.
export const STAGE_COLOR: Record<StageKey, string> = {
  filed: '#84b9f3',
  under_review: '#519ced',
  permitted: '#2370cd',
  partly_finished: '#1757ac',
}

// Underused lots on the map: folded to 3 groups (all-pairs cap for point maps).
export const UNDERUSED_GROUP: Record<UnderusedKey, 'vacant' | 'parking' | 'lowrise'> = {
  vacant: 'vacant',
  surface_parking: 'parking',
  parking_garage: 'parking',
  warehouse: 'lowrise',
  lowrise_retail_auto: 'lowrise',
}
export const UNDERUSED_GROUP_LABEL = {
  vacant: 'Vacant land',
  parking: 'Parking (lots & garages)',
  lowrise: 'Low-rise warehouse, retail & auto',
} as const
export const UNDERUSED_GROUP_COLOR = {
  vacant: '#257de0',
  parking: '#f47230',
  lowrise: '#00b894',
} as const
