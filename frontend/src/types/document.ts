export type DocumentStatus =
  | 'uploaded'
  | 'processing'
  | 'ready'
  | 'failed'

export interface Document {
  id: string
  tenant_id: string
  knowledge_base_id: string
  uploaded_by: string
  filename: string
  storage_key: string
  content_type: string
  file_size: number
  status: DocumentStatus | string
  error_message: string | null
}
