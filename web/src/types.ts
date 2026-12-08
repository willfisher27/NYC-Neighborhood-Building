// Shapes of the JSON written by pipeline/nychousing/build.py.

export type StageKey = 'filed' | 'under_review' | 'permitted' | 'partly_finished'
export type UnderusedKey =
  | 'vacant'
  | 'surface_parking'
  | 'parking_garage'
  | 'warehouse'
  | 'lowrise_retail_auto'

export interface Meta {
  built_at: string
  releases: {
    pluto: { version: string; released: string; source_dates: Record<string, string> }
    housingdb: { version: string; covers_through: string }
    dobnow: { filed_after: string }
  }
  tiles: { url: string; min_zoom: number } | null
  sources: Record<string, { id: string; title: string; pulled_at: string; rows: number }>
  years: [number, number]
  citywide: {
    built_net: number
    pipeline_net: number
    recent_net: number
    recent_jobs: number
    pct_built_std: number
    underused_lots: number
  }
}

export interface NtaIndexRow {
  code: string
  name: string
  borough: string
  non_residential: boolean
  homes_2020: number | null
  built_net: number
  built_per_1000: number | null
  pipeline_net: number
  pipeline_late: number
  pipeline_early: number
  pipeline_late_per_1000: number | null
  recent_net: number
  pct_built_std: number | null
  extra_aff_pct: number | null
  underused_lots: number
  underused_acres: number
}

export interface BuiltYear {
  year: number
  new_building: number
  alteration: number
  demolition: number
  net: number
  cumulative: number
}

export interface PipelineProject {
  job: string
  type: 'New Building' | 'Alteration' | 'Demolition'
  stage: StageKey
  address: string
  bbl: string | null
  units: number
  affordable_units: number | null
  filed: string | null
  permitted: string | null
  floors: number | null
  lat: number | null
  lon: number | null
}

export type RecentStageKey = 'filed' | 'under_review' | 'permitted'

export interface RecentProject {
  job: string
  type: string
  stage: RecentStageKey
  address: string
  bbl: string | null
  units: number
  filed: string | null
  permitted: string | null
  floors: number | null
  lat: number | null
  lon: number | null
}

export interface Capacity {
  eligible_lots: number
  built_area: number
  allowed_std_area: number
  allowed_aff_area: number
  pct_built_std: number | null
  pct_built_aff: number | null
  extra_aff_pct: number | null
  partly_residential_lots: number
  flag_landmark: number
  flag_histdist: number
  flag_ltdheight: number
  flag_splitzone: number
  flag_area_estimated: number
}

export interface UnderusedLot {
  bbl: string
  address: string | null
  category: UnderusedKey
  bldgclass: string
  zonedist1: string
  lotarea: number
  built_area: number
  allowed_area: number
  unused_area: number
  pct_built: number | null
  numfloors: number | null
  flag_landmark: boolean
  flag_histdist: boolean
  flag_edesig: boolean
  flag_city_owned: boolean
  lat: number | null
  lon: number | null
}

export interface Neighborhood {
  code: string
  name: string
  borough: string
  ntatype: string
  cdta2020: string
  cdtaname: string
  boundary: GeoJSON.Geometry
  built: { series: BuiltYear[]; total: number }
  permits: { year: number; net: number; jobs: number }[]
  pipeline: {
    stages: { stage: StageKey; label: string; units: number; jobs: number }[]
    early_units: number
    late_units: number
    projects: PipelineProject[]
  }
  recent: {
    stages: { stage: RecentStageKey; label: string; units: number; jobs: number }[]
    total: number
    projects: RecentProject[]
  }
  capacity: Partial<Capacity>
  underused: {
    summary: { category: UnderusedKey; label: string; lots: number; acres: number; unused_area: number }[]
    lots: UnderusedLot[]
    excluded_active_new_building: number
  }
}
