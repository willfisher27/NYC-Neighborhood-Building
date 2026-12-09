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
  tiles: { url: string; min_zoom: number; lots_url: string; lot_bucket: number } | null
  nearby: { cell_ft: number; points: Record<string, number> }
  underused_categories: Record<UnderusedKey, string>
  fast_track: { cdtas: string[]; announced: string; effective: string; through: string; source: string }
  rezonings: { since: string; project_url: string; projects: number; approved: number }
  combined_lots: { used_threshold: number; sites: number; lots: number }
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
  fast_track: boolean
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
  zoning_changes: { fast_track: boolean; rezonings: Rezoning[] }
  underused: {
    summary: { category: UnderusedKey; label: string; lots: number; acres: number; unused_area: number }[]
    lots: UnderusedLot[]
    excluded_active_new_building: number
    excluded_combined_site: number
  }
}

// ---- Address lookup (methodology.md §5) ----

/** One tax lot's PLUTO-derived details (R2 lot files, pipeline/nychousing/tiles.py LOT_COLUMNS). */
export interface LotDetail {
  bbl: string
  address: string | null
  nta2020: string | null
  landuse: string | null
  bldgclass: string | null
  zonedist1: string | null
  zonedist2: string | null
  zonedist3: string | null
  zonedist4: string | null
  overlay1: string | null
  overlay2: string | null
  spdist1: string | null
  spdist2: string | null
  spdist3: string | null
  ltdheight: string | null
  transitzone: string | null
  mih_opt1: number
  mih_opt2: number
  mih_opt3: number
  mih_opt4: number
  lotarea: number | null
  bldgarea: number | null
  resarea: number | null
  comarea: number | null
  numfloors: number | null
  unitsres: number | null
  yearbuilt: number | null
  builtfar: number | null
  residfar: number | null
  affresfar: number | null
  std_far: number | null
  wide_rule: number
  wide_frac: number | null
  built_area: number | null
  allowed_std_area: number | null
  allowed_aff_area: number | null
  pct_built_std: number | null
  housing_allowed: number
  capacity_eligible: number
  capacity_excluded_use: number
  is_nycha: number
  area_unknown: number
  flag_landmark: number
  flag_histdist: number
  flag_edesig: number
  flag_city_owned: number
  flag_area_estimated: number
  flag_ltdheight: number
  flag_splitzone: number
  latitude: number | null
  longitude: number | null
  x_2263: number | null
  y_2263: number | null
}

interface NearPoint {
  address: string | null
  bbl: string | null
  lat: number
  lon: number
  x: number
  y: number
  dist?: number // feet, filled in by the browser
}
export interface NearPipeline extends NearPoint {
  job: string
  type: string
  stage: StageKey
  units: number
  affordable_units: number | null
  filed: string | null
}
export interface NearRecent extends NearPoint {
  job: string
  type: string
  stage: RecentStageKey
  units: number
  filed: string | null
}
export interface NearUnderused extends NearPoint {
  bbl: string
  category: UnderusedKey
  zonedist1: string | null
  lotarea: number | null
  unused_area: number | null
  pct_built: number | null
}
export type RezoningStage = 'in_review' | 'filed' | 'approved'
export interface Rezoning {
  id: string
  name: string
  brief: string | null
  stage: RezoningStage
  approved: string | null
  certified: string | null
  filed: string | null
  mih: boolean
  city_plan: boolean
  after_pluto: boolean | null
  lots: number
}
export interface NearRezoning {
  id: string
  name: string
  stage: RezoningStage
  approved: string | null
  mih: boolean
  after_pluto: boolean | null
  bbl: string
  lat: number
  lon: number
  x: number
  y: number
  dist?: number
}
export interface NearAffordable {
  bbl: string
  affordable_units: number
  year: number | null
  x: number
  y: number
  dist?: number
}
export interface NearZoningLot {
  bbl: string
  site_id: string
  site_lots: number
  site_built: number | null
  site_allowed: number | null
  site_pct: number | null
  recorded: string | null
  doc_types: string[]
  members: string[]
  x: number
  y: number
  dist?: number
}
export interface NearbyCell {
  pipeline: NearPipeline[]
  recent: NearRecent[]
  underused: NearUnderused[]
  rezoning: NearRezoning[]
  affordable: NearAffordable[]
  zoning_lot: NearZoningLot[]
}
