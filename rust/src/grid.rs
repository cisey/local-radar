//! Offline scan grid. Coordinates use (latitude, longitude).
use std::collections::BTreeSet;

pub type Area = (f64, f64, f64, Option<i32>);
pub type Tile = (i32, u32, u32);
pub type Cell = (f64, f64, f64, i32);

/// Generate the original staggered circular grid.
pub fn izgara_noktalari(lat: f64, lon: f64, radius: f64, active: bool) -> Vec<(f64,f64,f64)> {
    if !active || radius <= 2.0 { return vec![(lat, lon, radius)]; }
    let mut step = 1.8_f64.max(radius * 0.55);
    let mut points = Vec::new();
    for _ in 0..4 {
        points.clear();
        let dy = step * 0.87;
        let cos = lat.to_radians().cos().max(0.2);
        let (mut j, mut y) = (0, -radius);
        while y <= radius + 1e-9 {
            let mut x = -radius + if j % 2 != 0 { step / 2.0 } else { 0.0 };
            while x <= radius + 1e-9 {
                if x*x + y*y <= radius*radius {
                    points.push((lat + y/111.0, lon + x/(111.0*cos), step*0.8));
                }
                x += step;
            }
            y += dy;
            j += 1;
        }
        if points.len() <= 30 { return points; }
        step *= 1.25;
    }
    points
}

/// Expand the staggered grids with legacy default-latitude zoom selection.
pub fn izgara_genislet(areas: &[Area], active: bool) -> Vec<Cell> {
    areas.iter().flat_map(|&(lat,lon,radius,_)| {
        izgara_noktalari(lat,lon,radius,active).into_iter().map(|(a,b,r)| (a,b,r,crate::geo::zoom_sec(r,37.0)))
    }).collect()
}

fn tile_xy(lat: f64, lon: f64, t: i32) -> (u32,u32) {
    let n = 2.0_f64.powi(t);
    let x = ((lon+180.0)/360.0*n).trunc().clamp(0.0,n-1.0);
    let y = ((1.0-lat.to_radians().tan().asinh()/std::f64::consts::PI)/2.0*n).trunc().clamp(0.0,n-1.0);
    (x as u32,y as u32)
}

fn tile_sinir((t,x,y): Tile) -> (f64,f64,f64,f64) {
    let n = 2.0_f64.powi(t);
    let lat = |v: u32| (std::f64::consts::PI*(1.0-2.0*f64::from(v)/n)).sinh().atan().to_degrees();
    (lat(y+1), f64::from(x)/n*360.0-180.0, lat(y), f64::from(x+1)/n*360.0-180.0)
}

/// Convert a slippy tile to the scan cell used by Python.
pub fn tile_hucre(tile: Tile) -> Cell {
    let (s,w,n,e) = tile_sinir(tile);
    let lat = (s+n)/2.0;
    (lat,(w+e)/2.0,40075.0*lat.to_radians().cos()/2.0_f64.powi(tile.0)/2.0,tile.0+1)
}

pub(crate) fn intersects(tile: Tile, areas: &[Area]) -> bool {
    let (s,w,n,e)=tile_sinir(tile);
    areas.iter().any(|&(lat,lon,r,_)| {
        let dy=0.0_f64.max(s-lat).max(lat-n)*111.0;
        let dx=0.0_f64.max(w-lon).max(lon-e)*111.0*lat.to_radians().cos().max(0.2);
        dx.hypot(dy)<=r
    })
}

/// Root zoom for nonempty areas with positive radii.
pub fn kok_seviye(areas: &[Area]) -> Option<i32> {
    areas.iter().map(|&(lat,_,r,_)| (40075.0*lat.to_radians().cos()/(2.0*r)).max(1.0).log2().floor() as i32)
        .min().map(|v| v.clamp(8,16))
}

/// Sorted, unique tiles intersecting at least one area.
/// The resource bound rejects oversized grids rather than returning partial results.
pub fn kok_kareleri(areas: &[Area], t: i32) -> Result<Vec<Tile>, &'static str> {
    if !(0..=22).contains(&t) { return Err("invalid tile zoom"); }
    let mut tiles=BTreeSet::new();
    let mut candidates=0_u64;
    for &(lat,lon,r,_) in areas {
        if !lat.is_finite() || !lon.is_finite() || !r.is_finite() || lat.abs()>85.0 || lon.abs()>180.0 || r<=0.0 {
            return Err("invalid scan area");
        }
        let dlat=r/111.0;
        let dlon=r/(111.0*lat.to_radians().cos().max(0.2));
        if lat-dlat < -85.0 || lat+dlat > 85.0 { return Err("area outside supported latitude"); }
        let (x0,y1)=tile_xy(lat-dlat,lon-dlon,t);
        let (x1,y0)=tile_xy(lat+dlat,lon+dlon,t);
        candidates += u64::from(x1-x0+1)*u64::from(y1-y0+1);
        if candidates>1_000_000 { return Err("grid candidate limit exceeded"); }
        for x in x0..=x1 { for y in y0..=y1 {
            if intersects((t,x,y),areas) { tiles.insert((t,x,y)); }
        }}
    }
    Ok(tiles.into_iter().collect())
}

/// Split one tile, preserving the legacy x-major ordering.
pub fn kare_bol((t,x,y): Tile) -> [Tile;4] {
    [(t+1,2*x,2*y),(t+1,2*x,2*y+1),(t+1,2*x+1,2*y),(t+1,2*x+1,2*y+1)]
}

/// Fixed-width scan grid; zero uses the default 1 km setting.
pub fn sabit_izgara_hucreleri(areas: &[Area], width: f64) -> Result<Vec<Cell>, &'static str> {
    if areas.is_empty() { return Ok(Vec::new()); }
    if !width.is_finite() { return Err("invalid cell width"); }
    let width=if width==0.0 {1.0} else {width.max(0.2)};
    let lat=areas.iter().map(|a| a.0).sum::<f64>()/areas.len() as f64;
    let cos=lat.to_radians().cos().max(0.2);
    let t=(8..=22).find(|&t| 40075.0*cos/2.0_f64.powi(t)<=width).unwrap_or(22);
    Ok(kok_kareleri(areas,t)?.into_iter().map(tile_hucre).collect())
}

/// Estimated searches, with checked multiplication.
pub fn arama_sayisi_tahmini(areas: &[Area], keywords: i64, width: f64) -> Result<u64,&'static str> {
    (sabit_izgara_hucreleri(areas,width)?.len() as u64).checked_mul(keywords.max(0) as u64).ok_or("search count overflow")
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn small_grid() {
        assert_eq!(izgara_noktalari(37.0,37.0,2.0,true),vec![(37.0,37.0,2.0)]);
        let a=[(37.01,37.79,1.2,None)];
        let cells=sabit_izgara_hucreleri(&a,1.0).unwrap();
        assert!(!cells.is_empty());
        assert_eq!(arama_sayisi_tahmini(&a,3,1.0).unwrap(),3*cells.len() as u64);
        assert!(kok_kareleri(&[(90.0,0.0,1.0,None)],15).is_err());
    }
}
