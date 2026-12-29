export function checkpointLimits(policy, limits) {
  if (!Array.isArray(limits) || !['legacy', 'disabled'].includes(policy)) throw Error('invalid checkpoint policy');
  return policy === 'legacy' ? limits : [];
}
