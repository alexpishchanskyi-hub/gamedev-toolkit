#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Components/StatusEffectSpec.h"
#include "WeaponBase.generated.h"

class UDamageModel;
class AProjectileBase;
class UNiagaraSystem;
class USoundBase;

UCLASS()
class EMBERFALL_API AWeaponBase : public AActor
{
	GENERATED_BODY()

public:
	AWeaponBase();

	void Fire();
	bool CanFire() const;

protected:
	virtual void BeginPlay() override;

	void DealDamage(AActor* Victim, const FVector& HitLocation);

	UPROPERTY(VisibleAnywhere, Category = "Weapon")
	TObjectPtr<USkeletalMeshComponent> Mesh;

	UPROPERTY(EditDefaultsOnly, Category = "Weapon")
	float BaseDamage = 20.f;

	UPROPERTY(EditDefaultsOnly, Category = "Weapon")
	float Cooldown = 0.6f;

	UPROPERTY(EditDefaultsOnly, Category = "Weapon")
	float Reach = 220.f;

	UPROPERTY(EditDefaultsOnly, Category = "Weapon")
	TSubclassOf<UDamageModel> DamageModelClass;

	UPROPERTY(EditDefaultsOnly, Category = "Weapon")
	TSubclassOf<AProjectileBase> ProjectileClass;

	UPROPERTY(EditDefaultsOnly, Category = "Weapon")
	FStatusEffectSpec OnHitEffect;

	UPROPERTY(EditDefaultsOnly, Category = "Effects")
	TObjectPtr<UNiagaraSystem> HitEffect;

	UPROPERTY(EditDefaultsOnly, Category = "Effects")
	TObjectPtr<USoundBase> SwingSound;

	UPROPERTY(Transient)
	TObjectPtr<UDamageModel> DamageModel;

private:
	float LastFireTime = -1000.f;
};
