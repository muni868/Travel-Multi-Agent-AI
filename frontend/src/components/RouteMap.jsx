/**
 * components/RouteMap.jsx — Geographic Route Map Component.
 *
 * Uses Leaflet.js and OpenStreetMap (free, no API key required).
 * - Expanded CITY_COORDS table with 80+ Indian cities/landmarks.
 * - Falls back to backend /api/geocode (Nominatim) for unknowns.
 * - Category-accurate marker icons based on place_type from itinerary.
 */

import { useEffect, useRef, useState } from 'react';
import { MapContainer, TileLayer, Marker, Popup, Polyline, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Fix Leaflet default icon asset URLs in React bundlers
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconUrl:       'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  shadowUrl:     'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

// ── Comprehensive coordinate table ────────────────────────────────────────────
const CITY_COORDS = {
  // Major Indian metros
  'delhi': [28.6139, 77.2090], 'new delhi': [28.6139, 77.2090],
  'mumbai': [19.0760, 72.8777], 'bombay': [19.0760, 72.8777],
  'bengaluru': [12.9716, 77.5946], 'bangalore': [12.9716, 77.5946],
  'hyderabad': [17.3850, 78.4867],
  'chennai': [13.0827, 80.2707], 'madras': [13.0827, 80.2707],
  'kolkata': [22.5726, 88.3639], 'calcutta': [22.5726, 88.3639],
  'pune': [18.5204, 73.8567],
  'ahmedabad': [23.0225, 72.5714],
  'jaipur': [26.9124, 75.7873],
  'surat': [21.1702, 72.8311],
  'lucknow': [26.8467, 80.9462],
  'kanpur': [26.4499, 80.3319],
  'nagpur': [21.1458, 79.0882],
  'indore': [22.7196, 75.8577],
  'bhopal': [23.2599, 77.4126],
  'visakhapatnam': [17.6868, 83.2185], 'vizag': [17.6868, 83.2185],
  'patna': [25.5941, 85.1376],
  'guwahati': [26.1445, 91.7362],

  // Kerala
  'kochi': [9.9312, 76.2673], 'cochin': [9.9312, 76.2673], 'ernakulam': [9.9816, 76.2999],
  'thiruvananthapuram': [8.5241, 76.9366], 'trivandrum': [8.5241, 76.9366],
  'kozhikode': [11.2588, 75.7804], 'calicut': [11.2588, 75.7804],
  'thrissur': [10.5276, 76.2144],
  // International cities & airport hubs
  'abu dhabi': [24.4539, 54.3773], 'auh': [24.4539, 54.3773], 'abu dhabi (auh)': [24.4539, 54.3773],
  'dubai': [25.2048, 55.2708], 'dxb': [25.2048, 55.2708], 'dubai (dxb)': [25.2048, 55.2708],
  'frankfurt': [50.1109, 8.6821], 'fra': [50.1109, 8.6821], 'frankfurt (fra)': [50.1109, 8.6821],
  'chicago': [41.8781, -87.6298], 'ord': [41.8781, -87.6298], 'chicago (ord)': [41.8781, -87.6298],
  'michigan': [44.3148, -85.6024], 'detroit': [42.3314, -83.0458], 'dtw': [42.3314, -83.0458],
  'london': [51.5074, -0.1278], 'lhr': [51.5074, -0.1278],
  'paris': [48.8566, 2.3522], 'cdg': [48.8566, 2.3522],
  'new york': [40.7128, -74.0060], 'jfk': [40.7128, -74.0060],
  'tokyo': [35.6762, 139.6503], 'nrt': [35.6762, 139.6503],
  'sydney': [-33.8688, 151.2093], 'syd': [-33.8688, 151.2093],
  'singapore': [1.3521, 103.8198], 'sin': [1.3521, 103.8198],

  // Kashmir & North India
  'srinagar': [34.0837, 74.7973],
  'dal lake': [34.1210, 74.8376], 'dal': [34.1210, 74.8376],
  'gulmarg': [34.0484, 74.3805],
  'pahalgam': [34.0161, 75.3147],
  'sonamarg': [34.3002, 75.2946],
  'leh': [34.1526, 77.5771],
  'ladakh': [34.2996, 78.2932],
  'jammu': [32.7266, 74.8570],
  'amritsar': [31.6340, 74.8723],
  'chandigarh': [30.7333, 76.7794],
  'shimla': [31.1048, 77.1734],
  'manali': [32.2396, 77.1887],
  'dharamshala': [32.2190, 76.3234],

  // Rajasthan
  'jodhpur': [26.2389, 73.0243],
  'udaipur': [24.5854, 73.7125],
  'jaisalmer': [26.9157, 70.9083],
  'pushkar': [26.4897, 74.5511],
  'ajmer': [26.4521, 74.6422],
  'bikaner': [28.0229, 73.3119],
  'mount abu': [24.5926, 72.7156],

  // UP & Varanasi region
  'varanasi': [25.3176, 82.9739], 'kashi': [25.3216, 83.0100],
  'sarnath': [25.3762, 83.0227],
  'agra': [27.1767, 78.0081],
  'mathura': [27.4924, 77.6737],
  'vrindavan': [27.5794, 77.7023],
  'allahabad': [25.4358, 81.8463], 'prayagraj': [25.4358, 81.8463],
  'ayodhya': [26.7922, 82.1998],

  // Goa & Maharashtra
  'goa': [15.2993, 74.1240], 'panaji': [15.4909, 73.8278], 'panjim': [15.4909, 73.8278],
  'north goa': [15.5436, 73.7849], 'south goa': [15.1596, 73.9992],
  'calangute': [15.5440, 73.7536], 'baga': [15.5541, 73.7517],
  'anjuna': [15.5739, 73.7396],
  'aurangabad': [19.8762, 75.3433],
  'nashik': [19.9975, 73.7898],
  'lonavala': [18.7537, 73.4023],

  // Andhra Pradesh & Telangana
  'vijayawada': [16.5062, 80.6480],
  'guntur': [16.3067, 80.4365],
  'tirupati': [13.6288, 79.4192],
  'bhadrachalam': [17.6689, 80.8935],
  'khammam': [17.2473, 80.1514],
  'warangal': [18.0000, 79.5881],

  // Karnataka
  'mysuru': [12.2958, 76.6394], 'mysore': [12.2958, 76.6394],
  'coorg': [12.3375, 75.8069], 'madikeri': [12.4244, 75.7382],
  'hampi': [15.3350, 76.4600],
  'mangalore': [12.9141, 74.8560],
  'hubli': [15.3647, 75.1240],

  // Tamil Nadu
  'madurai': [9.9252, 78.1198],
  'coimbatore': [11.0168, 76.9558],
  'ooty': [11.4064, 76.6932], 'udhagamandalam': [11.4064, 76.6932],
  'kodaikanal': [10.2381, 77.4892],
  'thanjavur': [10.7870, 79.1378], 'tanjore': [10.7870, 79.1378],
  'mahabalipuram': [12.6269, 80.1928], 'mamallapuram': [12.6269, 80.1928],
  'kanyakumari': [8.0883, 77.5385],
  'rameswaram': [9.2878, 79.3116],
  'trichy': [10.7905, 78.7047], 'tiruchirappalli': [10.7905, 78.7047],

  // Odisha
  'bhubaneswar': [20.2961, 85.8245],
  'puri': [19.8135, 85.8312],
  'konark': [19.8876, 86.1113],

  // North-East
  'shillong': [25.5788, 91.8933],
  'gangtok': [27.3314, 88.6138],
  'darjeeling': [27.0410, 88.2663],
  'imphal': [24.8170, 93.9368],

  // International
  'tokyo': [35.6762, 139.6503], 'kyoto': [35.0116, 135.7681], 'osaka': [34.6937, 135.5023],
  'paris': [48.8566, 2.3522], 'london': [51.5074, -0.1278], 'rome': [41.9028, 12.4964],
  'new york': [40.7128, -74.0060], 'dubai': [25.2048, 55.2708],
  'singapore': [1.3521, 103.8198], 'bangkok': [13.7563, 100.5018],
  'bali': [-8.4095, 115.1889], 'denpasar': [-8.6705, 115.2126],
  'kathmandu': [27.7172, 85.3240], 'colombo': [6.9271, 79.8612],
};

// ── Place-type → icon emoji mapping ──────────────────────────────────────────
const PLACE_TYPE_ICONS = {
  temple: '🛕', lake: '🏞️', mountain: '⛰️', beach: '🏖️', fort: '🏯',
  market: '🏪', museum: '🏛️', garden: '🌿', waterfall: '💧',
  city: '🏙️', monument: '🏟️', other: '📍',
  // Extra aliases
  start: '🟢', end: '🔴', hub: '🔵', return: '🔁', layover: '🛑',
};

// ── Coordinate resolution ─────────────────────────────────────────────────────
function getStaticCoords(name) {
  if (!name) return null;
  const norm = name.toLowerCase().trim();
  for (const [city, coords] of Object.entries(CITY_COORDS)) {
    if (norm.includes(city) || city.includes(norm)) return coords;
  }
  return null;
}

const _geocodeCache = {};

async function resolveCoords(name) {
  if (!name) return [20.5937, 78.9629];
  const cached = getStaticCoords(name);
  if (cached) return cached;

  if (_geocodeCache[name]) return _geocodeCache[name];

  try {
    const resp = await fetch(`/api/geocode?q=${encodeURIComponent(name)}`);
    const data = await resp.json();
    if (data.lat && data.lng) {
      const coords = [data.lat, data.lng];
      _geocodeCache[name] = coords;
      return coords;
    }
  } catch (_) {}

  // Hash-based fallback (India bounding box) as last resort
  const h = Math.abs(hashString(name.toLowerCase()));
  return [15.0 + (h % 1500) / 100.0, 73.0 + ((h >> 4) % 1500) / 100.0];
}

function hashString(str) {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    hash = (hash << 5) - hash + str.charCodeAt(i);
    hash |= 0;
  }
  return hash;
}

// ── Custom emoji divIcon ──────────────────────────────────────────────────────
function makeEmojiIcon(emoji) {
  return L.divIcon({
    html: `<div style="font-size:22px;line-height:1;filter:drop-shadow(1px 1px 2px rgba(0,0,0,.45))">${emoji}</div>`,
    className: '',
    iconAnchor: [11, 22],
    popupAnchor: [0, -22],
  });
}

function MapBoundsFitter({ points }) {
  const map = useMap();
  useEffect(() => {
    if (points && points.length > 0) {
      const bounds = L.latLngBounds(points);
      map.fitBounds(bounds, { padding: [40, 40] });
    }
  }, [points, map]);
  return null;
}

// ── Main Component ────────────────────────────────────────────────────────────
export default function RouteMap({ legs = [], days = [], origin, destination }) {
  const [stops, setStops] = useState([]);
  const [coordsList, setCoordsList] = useState([]);
  const [loading, setLoading] = useState(true);

  // Build a place_type lookup from days activities
  const placeTypeMap = {};
  (days || []).forEach(day => {
    (day.places || []).forEach(act => {
      if (act.name && act.place_type) {
        placeTypeMap[act.name.toLowerCase()] = act.place_type;
      }
    });
  });

  useEffect(() => {
    let cancelled = false;

    async function buildStops() {
      setLoading(true);
      const newStops = [];
      const newCoords = [];

      if (legs && legs.length > 0) {
        for (let i = 0; i < legs.length; i++) {
          const leg = legs[i];
          if (i === 0) {
            const c1 = await resolveCoords(leg.from_location);
            if (!cancelled) {
              newStops.push({ name: leg.from_location, coords: c1, type: 'start' });
              newCoords.push(c1);
            }
          }

          // For international flight legs, inject layover airports as intermediate waypoints
          const isIntlLeg = leg.segment_type === 'international_flight' || (leg.layovers && leg.layovers.length > 0);
          if (isIntlLeg && leg.layovers && leg.layovers.length > 0) {
            for (const layover of leg.layovers) {
              const airportKey = (layover.airport || '').toLowerCase().replace(/\s*\(.*\)/, '').trim();
              const cLay = await resolveCoords(airportKey) || await resolveCoords(layover.airport);
              if (!cancelled && cLay) {
                newStops.push({
                  name: `${layover.airport}`,
                  coords: cLay,
                  type: 'layover',
                  layoverDuration: layover.duration,
                });
                newCoords.push(cLay);
              }
            }
          }

          const c2 = await resolveCoords(leg.to_location);
          if (!cancelled) {
            const isReturn = leg.fallback_reason === 'Return journey';
            newStops.push({
              name: leg.to_location,
              coords: c2,
              type: isReturn ? 'return' : (i === legs.length - 1 ? 'end' : 'hub'),
              legInfo: leg,
              isIntlLeg,
            });
            newCoords.push(c2);
          }
        }
      } else if (origin && destination) {
        const c1 = await resolveCoords(origin);
        const c2 = await resolveCoords(destination);
        if (!cancelled) {
          newStops.push({ name: origin, coords: c1, type: 'start' });
          newStops.push({ name: destination, coords: c2, type: 'end' });
          newCoords.push(c1);
          newCoords.push(c2);
        }
      }

      // Also add activity pins from days
      for (const day of (days || [])) {
        for (const act of (day.places || [])) {
          if (act.location) {
            const c = await resolveCoords(act.location);
            if (!cancelled) {
              const pt = placeTypeMap[act.name?.toLowerCase()] || 'other';
              newStops.push({ name: act.name, coords: c, type: 'activity', placeType: pt });
            }
          }
        }
      }

      if (!cancelled) {
        setStops(newStops);
        setCoordsList(newCoords);
        setLoading(false);
      }
    }

    buildStops();
    return () => { cancelled = true; };
  }, [legs, days, origin, destination]);

  const defaultCenter = coordsList.length > 0 ? coordsList[0] : [20.5937, 78.9629];

  return (
    <div className="glass p-4 rounded-2xl border border-warm-border bg-warm-card shadow-warm-md overflow-hidden">
      <div className="flex items-center justify-between mb-3 px-1">
        <h3 className="font-heading font-bold text-warm-dark text-lg flex items-center gap-2">
          🗺️ Route &amp; Distance Map
        </h3>
        <div className="flex items-center gap-3">
          {loading && <span className="text-xs text-warm-muted animate-pulse">Resolving coordinates…</span>}
          <span className="text-xs text-warm-muted font-medium">
            OpenStreetMap · {legs.length} leg(s)
          </span>
        </div>
      </div>

      <div className="h-56 sm:h-72 md:h-80 w-full rounded-xl overflow-hidden border border-warm-border z-0 shadow-inner">
        <MapContainer center={defaultCenter} zoom={6} scrollWheelZoom={false} className="h-full w-full">
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          <MapBoundsFitter points={coordsList} />

          {/* Route polyline — ground/domestic legs in teal, international legs detected by presence of layover stops */}
          {coordsList.length > 1 && (
            <Polyline
              positions={coordsList}
              pathOptions={{ color: '#1B4B43', weight: 4, opacity: 0.85, dashArray: '6 6' }}
            />
          )}
          {/* International flight arc: bright orange dashed overlay for any leg containing layover stops */}
          {stops.filter(s => s.type === 'layover').length > 0 && coordsList.length > 1 && (
            <Polyline
              positions={coordsList}
              pathOptions={{ color: '#E07434', weight: 2.5, opacity: 0.65, dashArray: '4 8' }}
            />
          )}

          {/* Markers */}
          {stops.map((stop, i) => {
            let emoji;
            if (stop.type === 'activity') {
              emoji = PLACE_TYPE_ICONS[stop.placeType] || '📍';
            } else {
              emoji = PLACE_TYPE_ICONS[stop.type] || '📍';
            }
            return (
              <Marker key={i} position={stop.coords} icon={makeEmojiIcon(emoji)}>
                <Popup>
                  <div className="text-xs font-sans min-w-[130px]">
                    <strong className="text-sm block font-heading text-warm-dark">{stop.name}</strong>
                    {stop.type === 'start' && <span className="text-teal-700 font-bold">Origin 🟢</span>}
                    {stop.type === 'end'   && <span className="text-terracotta-600 font-bold">Destination 🔴</span>}
                    {stop.type === 'return' && <span className="text-amber-600 font-bold">Return leg 🔁</span>}
                    {stop.type === 'hub'   && <span className="text-amber-700 font-bold">Transit Hub 🔵</span>}
                    {stop.type === 'layover' && (
                      <div>
                        <span className="text-orange-700 font-bold">✈️ Layover Stop</span>
                        {stop.layoverDuration && (
                          <div className="text-stone-600 mt-1">Wait: <strong>{stop.layoverDuration}</strong></div>
                        )}
                      </div>
                    )}
                    {stop.type === 'activity' && (
                      <span className="text-teal-700 capitalize">
                        {PLACE_TYPE_ICONS[stop.placeType] || '📍'} {stop.placeType}
                      </span>
                    )}
                    {stop.legInfo && (
                      <div className="mt-1.5 pt-1.5 border-t border-warm-border text-stone-600 space-y-0.5">
                        <div>Mode: <strong className="capitalize">{stop.legInfo.mode}</strong></div>
                        {stop.legInfo.estimated_distance_km && (
                          <div>Dist: <strong>{stop.legInfo.estimated_distance_km} km</strong></div>
                        )}
                        <div>Duration: <strong>~{stop.legInfo.duration_hours || 1}h</strong></div>
                        {stop.legInfo.selected_tier && (
                          <div>Class: <strong>{stop.legInfo.selected_tier}</strong></div>
                        )}
                        {stop.legInfo.route_summary && (
                          <div>Route: <strong>{stop.legInfo.route_summary}</strong></div>
                        )}
                      </div>
                    )}
                  </div>
                </Popup>
              </Marker>
            );
          })}
        </MapContainer>
      </div>

      {/* Icon legend */}
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 px-1 text-xs text-warm-muted">
        {[['🟢','Origin'], ['🔴','Destination'], ['🔵','Transit Hub'], ['🔁','Return'],
          ['🛑','Layover Stop'], ['🛕','Temple'], ['🏞️','Lake'], ['⛰️','Mountain'],
          ['🏖️','Beach'], ['🏯','Fort'], ['🏛️','Museum']].map(([ico, lbl]) => (
          <span key={lbl} className="flex items-center gap-1"><span>{ico}</span>{lbl}</span>
        ))}
      </div>
    </div>
  );
}
