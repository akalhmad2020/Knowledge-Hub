export interface KnowledgeBase {
  id: string
  tenant_id: string
  name: string
  description: string | null
}

export interface KnowledgeBaseCreate {
  name: string
  description?: string
}

export interface KnowledgeBaseUpdate {
  name?: string
  description?: string
}
