import type { ContainerRecord } from '../types/api';

export const APPLICATION_SERVICES = ['api-gateway', 'user-service', 'product-service', 'order-service', 'payment-service'] as const;
export function isApplicationService(service: string): boolean {
  return (APPLICATION_SERVICES as readonly string[]).includes(service);
}

export function applicationContainerRows(inventory: Pick<import('../types/api').InfrastructureResponse, 'containers' | 'missing_services'>): Array<Pick<ContainerRecord, 'service' | 'status' | 'health'>> {
  const present = inventory.containers.filter((container) => isApplicationService(container.service));
  const presentNames = new Set(present.map((container) => container.service));
  const missing = inventory.missing_services
    .filter((service) => isApplicationService(service) && !presentNames.has(service))
    .map((service) => ({ service, status: 'missing', health: 'unknown' }));
  return [...present, ...missing];
}
