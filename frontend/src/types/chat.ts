export type ChatMessageRole = 'user' | 'assistant'

export interface Conversation {
  id: string
  tenant_id: string
  knowledge_base_id: string
  user_id: string
  title: string
  created_at: string
  updated_at: string
}

export interface ConversationCreate {
  knowledge_base_id: string
  title?: string
}

export interface ConversationUpdate {
  title: string
}

export interface ChatMessage {
  id: string
  conversation_id: string
  role: ChatMessageRole
  content: string
  created_at: string
}

export interface RAGConfidence {
  level: string
  score?: number | null
  reason?: string | null
}

export interface RAGChunk {
  document_id: string
  chunk_index: number
  text: string
  retrieval_score: number
  reranker_score: number | null
}

export interface ChatAnswer {
  conversation_id: string
  user_message: ChatMessage
  assistant_message: ChatMessage
  confidence: RAGConfidence
  chunks: RAGChunk[]
}

export interface ConversationDetail {
  conversation: Conversation
  messages: ChatMessage[]
}

export interface ConversationListResponse {
  conversations: Conversation[]
}