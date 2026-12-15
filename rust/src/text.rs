//! Turkish text helpers, ported from local_radar/text.py.
 
/// Normalizes Turkish letters for accent-insensitive searches.
///
/// ```
/// assert_eq!(local_radar::text::fold("İSTANBUL Çığ"), "istanbul cig");
/// ```
pub fn fold(s: &str) -> String {
    s.chars()
        .flat_map(|c| match c {
            'İ' | 'I' => 'i'.to_lowercase(),
            _ => c.to_lowercase(),
        })
        .map(|c| match c {
            'ı' => 'i',
            'ç' => 'c',
            'ğ' => 'g',
            'ö' => 'o',
            'ş' => 's',
            'ü' => 'u',
            'â' => 'a',
            'î' => 'i',
            'û' => 'u',
            _ => c,
        })
        .collect()
}

/// Capitalizes words using Turkish I/İ rules, preserving OSB.
pub fn tr_title(s: &str) -> String {
    let lower: String = s.chars().flat_map(|c| match c {
        'İ' => 'i'.to_lowercase(),
        'I' => 'ı'.to_lowercase(),
        _ => c.to_lowercase(),
    }).collect();
    lower.split_whitespace().map(|word| {
        if word == "osb" {
            return "OSB".to_owned();
        }
        let mut chars = word.chars();
        match chars.next() {
            Some(first) => {
                let head: String = match first {
                    'i' => "İ".to_owned(),
                    'ı' => "I".to_owned(),
                    _ => first.to_uppercase().collect(),
                };
                head + chars.as_str()
            }
            None => String::new(),
        }
    }).collect::<Vec<_>>().join(" ")
}

/// Detects the legacy permanent-closure phrases.
pub fn kapali_mi(s: &str) -> bool {
    let normalized = fold(s);
    normalized.contains("kalici olarak kapali") || normalized.contains("permanently closed")
}

/// Normalized key used to group popular places.
pub fn populer_anahtar(s: &str) -> String {
    let mut normalized = fold(s);
    for separator in [" - ", "-", "(", " | ", ","] {
        if let Some(index) = normalized.find(separator) {
            normalized.truncate(index);
        }
    }
    normalized.split_whitespace().collect::<Vec<_>>().join(" ")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn turkish_fold() {
        assert_eq!(fold("İstanbul IĞDIR ŞÛRÂ"), "istanbul igdir sura");
        assert_eq!(fold(""), "");
        assert_eq!(fold(&fold("Çeşme")), "cesme");
    }

    #[test]
    fn turkish_title() {
        assert_eq!(tr_title("  İSTANBUL\tIĞDIR osb "), "İstanbul Iğdır OSB");
        assert_eq!(tr_title(""), "");
    }

    #[test]
    fn closure() {
        assert!(kapali_mi("Kalıcı olarak kapalı"));
        assert!(kapali_mi("PERMANENTLY CLOSED"));
        assert!(!kapali_mi("Geçici olarak kapalı"));
    }

    #[test]
    fn popular_key() {
        assert_eq!(populer_anahtar("  Şampiyon   Kokoreç - Şube (1)"), "sampiyon kokorec");
        assert_eq!(populer_anahtar(""), "");
    }
}
