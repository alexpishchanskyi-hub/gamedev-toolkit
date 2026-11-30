#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "EmberCharacter.generated.h"

class USpringArmComponent;
class UCameraComponent;
class UHealthComponent;
class UInventoryComponent;
class UStatusEffectComponent;
class AWeaponBase;
class UInputAction;
struct FInputActionValue;

UCLASS()
class EMBERFALL_API AEmberCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	AEmberCharacter();

	UHealthComponent* GetHealth() const { return Health; }
	UInventoryComponent* GetInventory() const { return Inventory; }

protected:
	virtual void BeginPlay() override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

	void Move(const FInputActionValue& Value);
	void Look(const FInputActionValue& Value);
	void Attack();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	TObjectPtr<USpringArmComponent> CameraBoom;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	TObjectPtr<UCameraComponent> FollowCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Stats")
	TObjectPtr<UHealthComponent> Health;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Items")
	TObjectPtr<UInventoryComponent> Inventory;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Effects")
	TObjectPtr<UStatusEffectComponent> StatusEffects;

	UPROPERTY(EditDefaultsOnly, Category = "Combat")
	TSubclassOf<AWeaponBase> StartingWeapon;

	UPROPERTY(Transient)
	TObjectPtr<AWeaponBase> EquippedWeapon;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> MoveAction;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> LookAction;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> AttackAction;
};
