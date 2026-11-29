#include "Combat/DamageModel.h"
#include "Components/StatusEffectComponent.h"

float UDamageModel::Compute(float BaseDamage, const AActor* Target, bool& bOutCritical) const
{
	bOutCritical = FMath::FRand() < CritChance;
	float Damage = bOutCritical ? BaseDamage * CritMultiplier : BaseDamage;
	if (const UStatusEffectComponent* Effects = Target ? Target->FindComponentByClass<UStatusEffectComponent>() : nullptr)
	{
		if (Effects->Has(TEXT("Burning")))
		{
			Damage *= 1.f + BurningBonus;
		}
	}
	return Damage;
}
