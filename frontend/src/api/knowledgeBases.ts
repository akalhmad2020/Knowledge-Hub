import { apiRequest } from './client'
import type {
  KnowledgeBase,
  KnowledgeBaseCreate,
  KnowledgeBaseUpdate,
} from '../types/knowledgeBase'

function tenantQuery(tenantId: string): string {
  return `?tenant_id=${encodeURIComponent(tenantId)}`
}

export async function getKnowledgeBases(
  tenantId: string,
): Promise<KnowledgeBase[]> {
  return apiRequest<KnowledgeBase[]>(
    `/knowledge-bases${tenantQuery(tenantId)}`,
    {
      authenticated: true,
    },
  )
}

export async function createKnowledgeBase(
  tenantId: string,
  data: KnowledgeBaseCreate,
): Promise<KnowledgeBase> {
  return apiRequest<KnowledgeBase>(
    `/knowledge-bases${tenantQuery(tenantId)}`,
    {
      method: 'POST',
      authenticated: true,
      body: JSON.stringify(data),
    },
  )
}

export async function updateKnowledgeBase(
  tenantId: string,
  knowledgeBaseId: string,
  data: KnowledgeBaseUpdate,
): Promise<KnowledgeBase> {
  return apiRequest<KnowledgeBase>(
    `/knowledge-bases/${knowledgeBaseId}${tenantQuery(tenantId)}`,
    {
      method: 'PATCH',
      authenticated: true,
      body: JSON.stringify(data),
    },
  )
}

export async function deleteKnowledgeBase(
  tenantId: string,
  knowledgeBaseId: string,
): Promise<void> {
  await apiRequest<void>(
    `/knowledge-bases/${knowledgeBaseId}${tenantQuery(tenantId)}`,
    {
      method: 'DELETE',
      authenticated: true,
    },
  )
}
