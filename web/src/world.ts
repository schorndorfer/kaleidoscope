// What a world is, as the core defines it (core/world.py) and the manifest carries it.

/** Where on Earth a world's sun and moon are seen from. */
export interface Place {
  name: string;
  latitude: number; // degrees north
  longitude: number; // degrees east
}

export interface WorldJSON {
  id: string; // its assets' paths start with it
  title: string;
  place: Place;
  year: number;
  start: { space: string; view: string; day: number; hour: number };
  shade: string;
  license: string;
}
