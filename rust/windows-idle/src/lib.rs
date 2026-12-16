//! Windows-only thread-scoped system idle inhibition.
//! Win32 ABI calls are isolated here; application crates retain forbid(unsafe_code).
#![deny(unsafe_op_in_unsafe_fn)]
#![cfg(windows)]
use std::{io,marker::PhantomData,rc::Rc};
use windows_sys::Win32::System::Power::{SetThreadExecutionState,ES_CONTINUOUS,ES_SYSTEM_REQUIRED};

/// Must remain on the acquiring thread. Never requests display or away mode.
#[must_use]
pub struct IdleGuard{
    _thread_bound:PhantomData<Rc<()>>,
}
impl IdleGuard{
    pub fn acquire()->io::Result<Self>{
        // SAFETY: documented Win32 flags, no pointers or borrowed memory.
        // This changes the calling thread only, which owns the guard.
        let previous=unsafe{SetThreadExecutionState(ES_CONTINUOUS|ES_SYSTEM_REQUIRED)};
        if previous==0{return Err(io::Error::other("SetThreadExecutionState failed"));}
        Ok(Self{_thread_bound:PhantomData})
    }
}
impl Drop for IdleGuard{
    fn drop(&mut self){
        // SAFETY: guard is !Send and !Sync, so cleanup occurs on its own
        // thread. Clear this worker's request; no global power-plan changes.
        // Worker termination also releases thread-specific execution state.
        let _=unsafe{SetThreadExecutionState(ES_CONTINUOUS)};
    }
}
/// `IdleGuard` may not move to a different worker.
/// ```compile_fail
/// fn needs_send<T:Send>(){}
/// needs_send::<local_radar_windows_idle::IdleGuard>();
/// ```
pub fn thread_bound_contract(){}
