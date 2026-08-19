import { apiRequest } from './client'

export interface DocumentProcessingJob {
  id: string
  document_id: string
  tenant_id: string
  status: string
  attempts: number
  error_message: string | null
  started_at: string | null
  completed_at: string | null
  created_at: string
  updated_at: string
}

function tenantQuery(tenantId: string): string {
  return `?tenant_id=${encodeURIComponent(tenantId)}`
}

export async function createProcessingJob(
  tenantId: string,
  documentId: string,
): Promise<DocumentProcessingJob> {
  return apiRequest<DocumentProcessingJob>(
    `/document-processing/documents/${documentId}/jobs${tenantQuery(tenantId)}`,
    {
      method: 'POST',
      authenticated: true,
    },
  )
}

export async function processJob(
  tenantId: string,
  jobId: string,
): Promise<DocumentProcessingJob> {
  return apiRequest<DocumentProcessingJob>(
    `/document-processing/jobs/${jobId}/process${tenantQuery(tenantId)}`,
    {
      method: 'POST',
      authenticated: true,
    },
  )
}

export async function getLatestProcessingJob(
  tenantId: string,
  documentId: string,
): Promise<DocumentProcessingJob> {
  return apiRequest<DocumentProcessingJob>(
    `/document-processing/documents/${documentId}/jobs/latest${tenantQuery(tenantId)}`,
    {
      authenticated: true,
    },
  )
}

export async function getDocumentProcessingJobs(
  tenantId: string,
  documentId: string,
): Promise<DocumentProcessingJob[]> {
  return apiRequest<DocumentProcessingJob[]>(
    `/document-processing/documents/${documentId}/jobs${tenantQuery(tenantId)}`,
    {
      authenticated: true,
    },
  )
}
