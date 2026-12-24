import type { PetStyle } from './types.js';

export const petStyles: Record<PetStyle, { name: string; description: string }> = {
  crystal: { name: 'Cristal', description: 'Vidrio azul y aletas de luz.' },
  cloud: { name: 'Nube', description: 'Suave, redonda y de tonos perlados.' },
  orbit: { name: 'Órbita', description: 'Caparazón lunar y antenas luminosas.' },
  sprite: { name: 'Lucero', description: 'Pequeña exploradora flotante de luz.' },
  bloom: { name: 'Flor', description: 'Pétalos suaves y una silueta juguetona.' },
  aurora: { name: 'Aurora', description: 'Silueta de gota y reflejos de jade.' },
  ember: { name: 'Ámbar', description: 'Contorno de cometa y destellos cálidos.' },
  midnight: { name: 'Nocturna', description: 'Forma lunar, cristal oscuro y luz violeta.' },
  renewed: { name: 'Renovada', description: 'La Karen de siempre, con silueta más limpia.' },
  cape: { name: 'Capa', description: 'Capa violeta, broche y manos flotantes.' },
  nebula: { name: 'Nébula', description: 'Cielo estrellado y un anillo que vibra al escuchar.' },
  fox: { name: 'Zorra', description: 'Pelaje coral y cola con punta de luz.' },
  axolotl: { name: 'Ajolote', description: 'Rosa suave, con branquias en vez de orejas.' },
  dragon: { name: 'Dragoncita', description: 'Escamas menta, cuernos, alas y cola con gema.' },
};
