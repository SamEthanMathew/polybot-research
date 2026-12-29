/** Sound upper bound for 129 one-parent rollouts plus one committed action. */
export function decisionBound(frame,limit,horizon) {
  if(!Number.isSafeInteger(frame)||!Number.isSafeInteger(limit)||frame<0||frame>=limit||![0,3000].includes(horizon))
    throw Error('invalid decision bounds');
  const commit=Math.min(limit,frame+1000);
  const end=Math.min(limit,commit+horizon);
  return 129*(end-frame)+(commit-frame);
}
export function canStart(used,cap,frame,limit,horizon) {
  if(!Number.isSafeInteger(used)||!Number.isSafeInteger(cap)||used<0||cap<0||used>cap)
    throw Error('invalid budget');
  return used+decisionBound(frame,limit,horizon)<=cap;
}
