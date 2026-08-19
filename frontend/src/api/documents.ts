import { apiRequest } from './client'
import type { Document } from '../types/document'

function tenantQuery(tenantId: string): string {
  return `?tenant_id=${encodeURIComponent(tenantId)}`
}

export async function getDocuments(
  tenantId: string,
): Promise<Document[]> {
  return apiRequest<Document[]>(
    `/documents${tenantQuery(tenantId)}`,
    {
      authenticated: true,
    },
  )
}

export async function getDocumentsByKnowledgeBase(
  tenantId: string,
  knowledgeBaseId: string,
): Promise<Document[]> {
  return apiRequest<Document[]>(
    `/documents/knowledge-base/${knowledgeBaseId}${tenantQuery(tenantId)}`,
    {
      authenticated: true,
    },
  )
}

export async function getDocument(
  tenantId: string,
  documentId: string,
): Promise<Document> {
  return apiRequest<Document>(
    `/documents/${documentId}${tenantQuery(tenantId)}`,
    {
      authenticated: true,
    },
  )
}

export async function uploadDocument(
  tenantId: string,
  uploadedBy: string,
  knowledgeBaseId: string,
  file: File,
): Promise<Document> {
  const formData = new FormData()

  formData.append('file', file)

  return apiRequest<Document>(
    `/documents/upload?tenant_id=${encodeURIComponent(
      tenantId,
    )}&uploaded_by=${encodeURIComponent(
      uploadedBy,
    )}&knowledge_base_id=${encodeURIComponent(
      knowledgeBaseId,
    )}`,
    {
      method: 'POST',
      authenticated: true,
      body: formData,
    },
  )
}

export async function extractDocumentText(
  tenantId: string,
  documentId: string,
): Promise<{
  document_id: string
  text: string
  characters: number
}> {
  return apiRequest<{
    document_id: string
    text: string
    characters: number
  }>(
    `/documents/${documentId}/extract-text${tenantQuery(
      tenantId,
    )}`,
    {
      method: 'POST',
      authenticated: true,
    },
  )
}
