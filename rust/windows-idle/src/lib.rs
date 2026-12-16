//! Windows-only thread-scoped system idle inhibition.
//! Win32 ABI calls are isolated here; application crates retain forbid(unsafe_code).
#![deny(unsafe_op_in_unsafe_fn)]
#![cfg(windows)]
use std::{cell::Cell,io,marker::PhantomData,rc::Rc};
use windows_sys::Win32::System::Power::{SetThreadExecutionState,ES_CONTINUOUS,ES_SYSTEM_REQUIRED};

thread_local!{static ACTIVE:Cell<bool>=const{Cell::new(false)};}

/// Must remain on the acquiring thread. Never requests display or away mode.
#[must_use]
pub struct IdleGuard{
    _thread_bound:PhantomData<Rc<()>>,
}
impl IdleGuard{
    pub fn acquire()->io::Result<Self>{
        if ACTIVE.with(Cell::get){return Err(io::Error::other("idle guard already active on this thread"));}
        // SAFETY: documented Win32 flags, no pointers or borrowed memory.
        // This changes the calling thread only, which owns the guard.
        let previous=unsafe{SetThreadExecutionState(ES_CONTINUOUS|ES_SYSTEM_REQUIRED)};
        if previous==0{return Err(io::Error::other("SetThreadExecutionState failed"));}
        ACTIVE.with(|active|active.set(true));
        Ok(Self{_thread_bound:PhantomData})
    }
}
impl Drop for IdleGuard{
    fn drop(&mut self){
        // SAFETY: guard is !Send and !Sync, so cleanup occurs on its own
        // thread. Clear this worker's request; no global power-plan changes.
        // Worker termination also releases thread-specific execution state.
        let _=unsafe{SetThreadExecutionState(ES_CONTINUOUS)};
        ACTIVE.with(|active|active.set(false));
    }
}
/// `IdleGuard` may not move to a different worker.
/// ```compile_fail
/// fn needs_send<T:Send>(){}
/// needs_send::<local_radar_windows_idle::IdleGuard>();
/// ```
pub fn thread_bound_contract(){}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn rejects_nested_guard_and_reacquires_after_drop(){
        // Windows API smoke test, not proof of physical sleep behavior.
        let first=IdleGuard::acquire().expect("Windows idle request failed");
        assert!(IdleGuard::acquire().is_err());
        drop(first);
        let second=IdleGuard::acquire().expect("Windows idle request did not release");
        drop(second);
    }
    #[test]
    fn overlapping_thread_guards_and_panic_cleanup(){
        let waiting=IdleGuard::acquire().expect("waiting thread");
        let worker=std::thread::spawn(||{
            let _worker=IdleGuard::acquire().expect("independent worker thread");
            assert!(IdleGuard::acquire().is_err());
        });
        worker.join().unwrap();
        assert!(IdleGuard::acquire().is_err(),"worker must not clear waiting thread guard");
        drop(waiting);
        let result=std::panic::catch_unwind(||{
            let _guard=IdleGuard::acquire().unwrap();
            panic!("intentional unwind");
        });
        assert!(result.is_err());
        drop(IdleGuard::acquire().expect("guard must release on unwind"));
    }

}
