@0xbadbadbadbadbad5;

using Cxx = import "/capnp/c++.capnp";
$Cxx.namespace("rpp::runtime");

const protocolVersion :UInt32 = 1;

interface PluginRuntime {
  ping @0 ();
  shutdown @1 ();
  listAdapters @2 () -> (adapters :List(AdapterInfo));
  getComponentCapability @3 (name :Text) -> (pluginRef :Capability);
  getProtocolVersion @4 () -> (version :UInt32);
  # Names are discovery keys only. Lifecycle operations use a loaded instance's
  # immutable ID, so an unloaded/reloaded replacement cannot be controlled by
  # a stale client request.
  configureComponent @5 (instanceIds :List(Text)) -> (result :LifecycleResult);
  cleanupComponent @6 (instanceIds :List(Text)) -> (result :LifecycleResult);
  # Return every hosted slot and every registered component. Clients select a
  # connection locally, then use immutable instance IDs for lifecycle calls.
  listComponents @7 () -> (components :List(ComponentInfo));
  # handoverStates follows instanceIds order. An empty list means cold activation.
  activateComponent @8 (
    instanceIds :List(Text), handoverStates :List(HandoverState)
  ) -> (result :LifecycleResult);
  deactivateComponent @9 (instanceIds :List(Text)) -> (result :LifecycleResult);
  loadComponent @10 (component :ComponentServerComponent) -> (result :LifecycleResult);
  unloadComponent @11 (instanceIds :List(Text)) -> (result :LifecycleResult);
  # Reactivate a replacement only when its previous instance was active.
  reloadComponent @12 (
    instanceIds :List(Text), handoverStates :List(HandoverState)
  ) -> (result :LifecycleResult);
  # Resolve IDs across hosted slots, then deactivate and activate in list order.
  # handoverStates follows activate order, independently of the outgoing IDs.
  switchComponents @13 (
    deactivate :List(Text), activate :List(Text), handoverStates :List(HandoverState)
  ) -> (result :LifecycleResult);
  # Apply a batch to one loaded instance. Return the committed overrides on success.
  overrideParameters @14 (instanceId :Text, overrides :List(ParameterEntry)) -> (
    result :LifecycleResult, parameters :List(ParameterEntry)
  );
}

struct ParameterEntry {
  name @0 :Text;
  value @1 :ParameterValue;
}

struct ParameterValue {
  union {
    null @0 :Void;
    boolean @1 :Bool;
    integer @2 :Int64;
    floatingPoint @3 :Float64;
    text @4 :Text;
    array @5 :List(ParameterValue);
    object @6 :List(ParameterEntry);
  }
}

struct LifecycleResult {
  success @0 :Bool;
  message @1 :Text;
}

struct AdapterInfo {
  name @0 :Text;
  createdAt @1 :UInt64;
  pluginType @2 :Text;
  pluginName @3 :Text;
}

# Each plugin adapter encodes and decodes its concrete lifecycle-state type.
# A zero schema ID and null payload mean cold activation for this entry.
struct HandoverState {
  schemaId @0 :UInt64;
  payload @1 :AnyPointer;
}

struct ComponentInfo {
  name @0 :Text;
  instanceId @1 :Text;
  pluginType @2 :Text;
  pluginName @3 :Text;
  state @4 :Text;
  connectionName @5 :Text;
}

# The per-component input already accepted by component_server. The server
# owns the target slot identified by connectionName and verifies the component
# is a top-level record before it loads it.
struct ComponentServerComponent {
  componentPath @0 :Text;
  pluginName @1 :Text;
  connectionName @2 :Text;
}
