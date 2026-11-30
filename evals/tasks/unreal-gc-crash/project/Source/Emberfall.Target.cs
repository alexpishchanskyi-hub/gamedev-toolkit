using UnrealBuildTool;

public class EmberfallTarget : TargetRules
{
	public EmberfallTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Emberfall");
	}
}
