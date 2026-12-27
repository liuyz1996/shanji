// Motion samples for Windows. This dev-only tool requires motion@12.43.0.
// Run in a temporary Node project, not in the desktop client. Output is
// embedded in ui/motion.js, so there is no runtime package or network fetch.
import { spring } from 'motion';

function curve(duration, bounce, lead=1) {
  const model = spring({keyframes:[0,1], duration, bounce});
  const points = Array.from({length:17}, (_,i) => {
    const t = i/16;
    // Give the first few frames room to show the selection leaving its origin.
    const phase = t*(lead+(1-lead)*t);
    return Number(model.next(duration*phase).value.toFixed(4));
  });
  return 'linear(' + points.join(',') + ')';
}
console.log('glide', curve(320,0.16,0.5));
console.log('settle', curve(200,0));
