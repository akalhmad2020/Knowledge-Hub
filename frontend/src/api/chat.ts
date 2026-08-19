import { apiRequest } from './client'
import type {
  ChatAnswer,
  ChatMessage,
  Conversation,
  ConversationCreate,
  ConversationDetail,
  ConversationListResponse,
  ConversationUpdate,
} from '../types/chat'

function tenantQuery(tenantId: string): string {
  return `?tenant_id=${encodeURIComponent(tenantId)}`
}

export async function getConversations(
  tenantId: string,
): Promise<Conversation[]> {
  const response =
    await apiRequest<ConversationListResponse>(
      `/chat/conversations${tenantQuery(tenantId)}`,
      {
        authenticated: true,
      },
    )

  return response.conversations
}

export async function createConversation(
  tenantId: string,
  data: ConversationCreate,
): Promise<Conversation> {
  return apiRequest<Conversation>(
    `/chat/conversations${tenantQuery(tenantId)}`,
    {
      method: 'POST',
      authenticated: true,
      body: JSON.stringify(data),
    },
  )
}

export async function getConversation(
  tenantId: string,
  conversationId: string,
): Promise<ConversationDetail> {
  return apiRequest<ConversationDetail>(
    `/chat/conversations/${conversationId}${tenantQuery(tenantId)}`,
    {
      authenticated: true,
    },
  )
}

export async function updateConversation(
  tenantId: string,
  conversationId: string,
  data: ConversationUpdate,
): Promise<Conversation> {
  return apiRequest<Conversation>(
    `/chat/conversations/${conversationId}${tenantQuery(tenantId)}`,
    {
      method: 'PATCH',
      authenticated: true,
      body: JSON.stringify(data),
    },
  )
}

export async function deleteConversation(
  tenantId: string,
  conversationId: string,
): Promise<void> {
  await apiRequest<void>(
    `/chat/conversations/${conversationId}${tenantQuery(tenantId)}`,
    {
      method: 'DELETE',
      authenticated: true,
    },
  )
}

export async function getMessages(
  tenantId: string,
  conversationId: string,
): Promise<ChatMessage[]> {
  return apiRequest<ChatMessage[]>(
    `/chat/conversations/${conversationId}/messages${tenantQuery(tenantId)}`,
    {
      authenticated: true,
    },
  )
}

export async function sendMessage(
  tenantId: string,
  conversationId: string,
  content: string,
): Promise<ChatAnswer> {
  return apiRequest<ChatAnswer>(
    `/chat/conversations/${conversationId}/messages${tenantQuery(tenantId)}`,
    {
      method: 'POST',
      authenticated: true,
      body: JSON.stringify({
        content,
      }),
    },
  )
}