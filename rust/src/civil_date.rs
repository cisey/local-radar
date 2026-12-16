//! Narrow Gregorian calendar support for Local Radar's dd.mm.yyyy dates
//! and fixed UTC+03:00 scheduling. No timezone database or locale parsing.
use std::time::{Duration,SystemTime,UNIX_EPOCH};

#[derive(Debug,Clone,Copy,PartialEq,Eq,PartialOrd,Ord)]
pub struct Date(i64);
fn leap(y:i64)->bool{y%4==0&&(y%100!=0||y%400==0)}
fn month_days(y:i64,m:i64)->i64{
    match m{1|3|5|7|8|10|12=>31,4|6|9|11=>30,2 if leap(y)=>29,2=>28,_=>0}
}
fn before_year(y:i64)->i64{let n=y-1;365*n+n/4-n/100+n/400}
fn numeric(s:&str,max:usize)->Result<i64,&'static str>{
    if s.is_empty()||s.len()>max||!s.bytes().all(|b|b.is_ascii_digit()){return Err("invalid date/time digits");}
    s.parse().map_err(|_|"invalid date/time digits")
}
impl Date{
    pub fn parse(s:&str)->Result<Self,&'static str>{
        let mut parts=s.split('.');
        let d=numeric(parts.next().ok_or("day missing")?,2)?;
        let m=numeric(parts.next().ok_or("month missing")?,2)?;
        let y=numeric(parts.next().ok_or("year missing")?,4)?;
        if parts.next().is_some()||!(1..=9999).contains(&y)||d<1||d>month_days(y,m){return Err("invalid Gregorian date");}
        Ok(Self(before_year(y)+(1..m).map(|i|month_days(y,i)).sum::<i64>()+d-1))
    }
    pub fn days_since(self,other:Self)->i64{self.0-other.0}
    fn from_epoch_days(days:i64)->Result<Self,&'static str>{
        let ordinal=days.checked_add(before_year(1970)).ok_or("date overflow")?;
        if ordinal<0||ordinal>=before_year(10000){return Err("date out of range");}
        Ok(Self(ordinal))
    }
    fn epoch_days(self)->i64{self.0-before_year(1970)}
    pub fn format(self)->String{
        let mut low=1;
        let mut high=10000;
        while high-low>1{let mid=(low+high)/2;if before_year(mid)<=self.0{low=mid;}else{high=mid;}}
        let mut day=self.0-before_year(low);
        let mut month=1;
        while day>=month_days(low,month){day-=month_days(low,month);month+=1;}
        format!("{:02}.{:02}.{:04}",day+1,month,low)
    }
}
pub fn turkey_date(now:SystemTime)->Result<String,&'static str>{
    let local=now.checked_add(Duration::from_secs(3*3600)).ok_or("clock overflow")?;
    let elapsed=local.duration_since(UNIX_EPOCH).map_err(|_|"clock before Unix epoch")?;
    let days=i64::try_from(elapsed.as_secs()/86400).map_err(|_|"clock out of range")?;
    Ok(Date::from_epoch_days(days)?.format())
}
pub fn turkey_schedule(s:&str)->Result<SystemTime,&'static str>{
    let mut parts=s.split_whitespace();
    let date=Date::parse(parts.next().ok_or("date missing")?)?;
    let clock=parts.next().ok_or("time missing")?;
    if parts.next().is_some(){return Err("unexpected date/time text");}
    let (hour,minute)=clock.split_once(':').ok_or("time missing colon")?;
    let h=numeric(hour,2)?;let m=numeric(minute,2)?;
    if h>23||m>59{return Err("invalid clock time");}
    let seconds=date.epoch_days()*86400+h*3600+m*60-3*3600;
    if seconds>=0{UNIX_EPOCH.checked_add(Duration::from_secs(seconds as u64))}
    else{UNIX_EPOCH.checked_sub(Duration::from_secs(seconds.unsigned_abs()))}.ok_or("schedule outside system clock range")
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn gregorian_centuries_and_ordinals(){
        for s in ["29.02.1900","29.02.2100","31.04.2026","00.01.2026","1.13.2026","01.01.0000","01.01.10000","01.01.2026x"]{assert!(Date::parse(s).is_err(),"{s}");}
        assert_eq!(Date::parse("29.02.2000").unwrap().format(),"29.02.2000");
        assert_eq!(Date::parse("01.03.2024").unwrap().days_since(Date::parse("28.02.2024").unwrap()),2);
        assert_eq!(Date::parse("01.03.2100").unwrap().days_since(Date::parse("28.02.2100").unwrap()),1);
        assert_eq!(Date::parse("01.01.1970").unwrap().epoch_days(),0);
        assert_eq!(Date::parse("01.01.2000").unwrap().epoch_days(),10957);
        assert_eq!(Date::parse("31.12.9999").unwrap().format(),"31.12.9999");
        for day in 0..146097{
            let date=Date::from_epoch_days(day).unwrap();
            assert_eq!(Date::parse(&date.format()).unwrap(),date);
        }
    }
    #[test]
    fn fixed_offset_midnight_and_invalid_clock(){
        let utc=UNIX_EPOCH+Duration::from_secs(21*3600);
        assert_eq!(turkey_date(utc).unwrap(),"02.01.1970");
        assert_eq!(turkey_date(utc-Duration::from_secs(1)).unwrap(),"01.01.1970");
        assert_eq!(turkey_schedule("02.01.1970 00:00").unwrap(),utc);
        assert_eq!(turkey_schedule("01.01.1970 03:00").unwrap(),UNIX_EPOCH);
        for s in ["01.01.2026 24:00","01.01.2026 12:60","01.01.2026 12:00 extra","01.01.2026","31.02.2026 10:00"]{assert!(turkey_schedule(s).is_err(),"{s}");}
    }
}
