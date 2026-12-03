export type ModelId =
  | 'wan22'
  | 'hunyuan15'
  | 'ltx_video'
  | 'cogvideox'
  | 'mochi1'

export type Orientation =
  | 'landscape'
  | 'portrait'
  | 'square'

export interface VideoModel {
  id: ModelId
  name: string
  developer: string
  status: string
  training_verified: boolean
}

export interface VideoModelProfile {
  name: string
  developer: string
  trainer: string
  status: string
  video_format: string
  codec: string
  fps: number
  resolutions: Partial<
    Record<Orientation, [number, number]>
  >
  frame_buckets: number[]
  caption_format: string
  caption_language: string
  caption_layout: string
  keep_audio: boolean
  aspect_ratio_bucketing: boolean
  training_verified: boolean
  variant?: string
  dataset_config?: string
  bucket_mode?: string
  trainer_revision?: string
  embedding_required?: boolean
}

export interface ModelsResponse {
  models: VideoModel[]
}

export interface ModelProfileResponse {
  id: ModelId
  profile: VideoModelProfile
}
