/** A beat can draw a footage box only when it has a picture or a clip. An empty path is not media. */
export function hasMedia(beat: { image?: string; video?: string } | undefined): boolean {
  if (!beat) return false;
  return Boolean(beat.video?.trim() || beat.image?.trim());
}
