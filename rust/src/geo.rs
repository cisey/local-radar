//! Offline geographic helpers; no network or browser calls.
use regex::Regex;
use std::sync::OnceLock;
static COORDINATES: OnceLock<Regex> = OnceLock::new();

/// Extract place coordinates from the same URL pattern as Python.
/// Viewport coordinates (@lat,lon) are not place coordinates.
pub fn koordinat(link: &str) -> Option<(f64, f64)> {
    let regex = COORDINATES.get_or_init(|| Regex::new(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)").expect("valid coordinate pattern"));
    let capture = regex.captures(link)?;
    let point=(capture.get(1)?.as_str().parse().ok()?, capture.get(2)?.as_str().parse().ok()?);
    valid_coordinates(point).then_some(point)
}

pub fn valid_coordinates((lat,lon):(f64,f64))->bool{
    lat.is_finite()&&lon.is_finite()&&(-90.0..=90.0).contains(&lat)&&(-180.0..=180.0).contains(&lon)
}

/// Great-circle distance in kilometres using the legacy 6371 km radius.
/// Clamp roundoff at antipodal endpoints to keep the result finite.
pub fn mesafe_km(a: (f64, f64), b: (f64, f64)) -> f64 {
    let (p1, p2) = (a.0.to_radians(), b.0.to_radians());
    let dp = p2 - p1;
    let dl = (b.1 - a.1).to_radians();
    let h = (dp / 2.0).sin().powi(2) + p1.cos() * p2.cos() * (dl / 2.0).sin().powi(2);
    2.0 * 6371.0 * h.clamp(0.0, 1.0).sqrt().asin()
}

/// Map viewport width at a given latitude and zoom.
pub fn kenar_km(lat: f64, zoom: i32) -> f64 {
    700.0 * 156.543 * lat.to_radians().cos() / 2.0_f64.powi(zoom)
}

/// Select a zoom level using the original 2 percent margin.
pub fn zoom_sec(yaricap: f64, lat: f64) -> i32 {
    (8..=17).rev().find(|&z| kenar_km(lat, z) >= 2.0 * yaricap * 1.02).unwrap_or(8)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn coordinates() {
        assert_eq!(koordinat("!3d37.01!4d37.79"), Some((37.01, 37.79)));
        assert_eq!(koordinat("@37.01,37.79,15z"), None);
        assert_eq!(koordinat("!3d91.00!4d181.00"),None);
        assert_eq!(koordinat("!3d-90.00!4d180.00"),Some((-90.0,180.0)));
    }
    #[test]
    fn distance() {
        assert_eq!(mesafe_km((37.0, 37.0), (37.0, 37.0)), 0.0);
        assert!((mesafe_km((0.0, 0.0), (0.0, 1.0)) - 111.1949266).abs() < 1e-6);
        assert!(mesafe_km((0.0, 0.0), (0.0, 180.0)).is_finite());
    }
}
