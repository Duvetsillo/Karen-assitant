export const PET_SCALE = { min: 0.5, max: 2 } as const;
/** Room for the status above Karen and the buttons and message below her, in pixels. */
export const PET_CHROME = { top: 34, bottom: 116, minWidth: 250 } as const;
export interface Rectangle {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Keep the pet's feet and horizontal center steady, and preserve her aspect ratio. */
export function petBounds(scale: number, previous: Rectangle, area: Rectangle): Rectangle {
  const chrome = PET_CHROME.top + PET_CHROME.bottom;
  const fit = Math.min(scale, area.width / 380, (area.height - chrome) / 440);
  const width = Math.max(PET_CHROME.minWidth, Math.round(380 * fit));
  const height = Math.round(440 * fit) + chrome;
  return {
    width,
    height,
    x: Math.round(Math.max(area.x, Math.min(area.x + area.width - width, previous.x + (previous.width - width) / 2))),
    y: Math.round(Math.max(area.y, Math.min(area.y + area.height - height, previous.y + previous.height - height))),
  };
}
