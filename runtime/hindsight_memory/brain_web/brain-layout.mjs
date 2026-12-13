export function hash(value) {
  let result = 2166136261;
  for (const character of value) result = Math.imul(result ^ character.charCodeAt(0), 16777619);
  return result >>> 0;
}

export function position(identifier, width, height) {
  let seed = hash(identifier) || 1;
  const side = seed & 1 ? 1 : -1;
  const random = () => {
    seed ^= seed << 13; seed ^= seed >>> 17; seed ^= seed << 5;
    return (seed >>> 0) / 4294967296;
  };
  let x = 0, y = 0;
  for (let attempt = 0; attempt < 100; attempt++) {
    x = random() * 2 - 1; y = random() * 2 - 1;
    if (x * x + y * y < .94) break;
  }
  return {x: width * (.5 + side * .19 + x * .175), y: height * (.46 + y * .285)};
}

export function nearest(points, x, y, radius = 13) {
  let best = null, distance = radius * radius;
  for (const point of points) {
    const current = (x - point.x) ** 2 + (y - point.y) ** 2;
    if (current < distance) { best = point; distance = current; }
  }
  return best;
}
