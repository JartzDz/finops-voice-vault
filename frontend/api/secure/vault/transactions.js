import { handleVault } from '../../../server/vault-gateway.js'

export default { fetch: (request) => handleVault(request) }
