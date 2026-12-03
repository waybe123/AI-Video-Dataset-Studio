export type CategoryId =
  | 'automotive'
  | 'aviation'
  | 'marine'
  | 'architecture'
  | 'nature'

export interface VideoCategory {
  id: CategoryId
  name: string
}

export interface CategoriesResponse {
  categories: VideoCategory[]
  custom_categories_allowed: boolean
}
